"""Use cases shared by the API and the demo seeder."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.graph import run_intake
from app.delivery import deliver_approved_reply, display_destination
from app.metrics import (
    CATEGORIES,
    CATEGORY_LABELS,
    DEFAULT_HOURLY_RATE,
    DEFAULT_MANUAL_MINUTES,
    DEFAULT_REVIEW_SECONDS,
    compute_savings,
    normalize_manual_minutes,
)
from app.models import AppSetting, AuditEvent, Item, utcnow
from app.schemas import DashboardOut, ProviderInfo


class IntakeError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def ensure_settings(session: Session) -> AppSetting:
    row = session.get(AppSetting, 1)
    if row is None:
        row = AppSetting(
            id=1,
            hourly_rate=DEFAULT_HOURLY_RATE,
            review_seconds=DEFAULT_REVIEW_SECONDS,
            manual_minutes=dict(DEFAULT_MANUAL_MINUTES),
        )
        session.add(row)
        session.flush()
    return row


def process_item(session: Session, item_id: int):
    item = session.get(Item, item_id)
    if item is None:
        raise IntakeError("Item not found.", 404)
    if item.status != "pending":
        raise IntakeError("Only a pending item can be sent through the agent.", 409)
    result = run_intake(
        subject=item.subject,
        body=item.body,
        source=item.source,
        pdf_path=item.pdf_path,
        pdf_name=item.pdf_name,
        sender_name=item.sender_name,
        sender_email=item.sender_email,
    )
    item.body = result.get("body") or item.body
    item.category = result.get("category")
    item.confidence = result.get("confidence")
    item.urgency = result.get("urgency")
    item.extracted = result.get("extracted") or {}
    item.queue = result.get("queue")
    item.suggested_reply = result.get("suggested_reply")
    item.next_action = result.get("next_action")
    item.handling_ms = result.get("handling_ms")
    item.status = "ready"
    item.final_reply = None
    item.reviewed_at = None
    for event in result.get("trace") or []:
        session.add(
            AuditEvent(
                item_id=item.id,
                step=event["step"],
                decision=event["decision"],
                reasoning=event["reasoning"],
                provider=event["provider"],
            )
        )
    session.flush()
    return item


def review_item(
    session: Session,
    item_id: int,
    *,
    action: str,
    reply: str | None,
    note: str | None,
) -> tuple[Item, str]:
    item = session.get(Item, item_id)
    if item is None:
        raise IntakeError("Item not found.", 404)
    if item.status != "ready":
        raise IntakeError("This item is not waiting for review.", 409)

    note = (note or "").strip() or None
    if action == "reject":
        item.status = "rejected"
        item.final_reply = None
        item.reviewer_note = note
        item.reviewed_at = utcnow()
        receipt = "Draft rejected. Nothing was sent."
        reasoning = note or "Reviewer rejected the draft. No message was sent."
        decision = "rejected"
    elif action == "approve":
        proposed = (reply if reply is not None else item.suggested_reply) or ""
        proposed = proposed.strip()
        if not proposed:
            raise IntakeError("Add a reply before approving, or reject the draft.", 400)
        edited = proposed != (item.suggested_reply or "").strip()
        item.final_reply = proposed
        item.status = "approved"
        item.reviewer_note = note
        item.reviewed_at = utcnow()
        recipient = (item.extracted or {}).get("email") or item.sender_email
        receipt = deliver_approved_reply(recipient=recipient, body=proposed, category=item.category)
        decision = "approved_with_edits" if edited else "approved"
        reasoning = receipt if not edited else f"Reviewer edited the draft before approval. {receipt}"
        if note:
            reasoning = f"{reasoning} Note: {note}"
    else:
        raise IntakeError("Action must be approve or reject.", 400)

    session.add(
        AuditEvent(
            item_id=item.id,
            step="review",
            decision=decision,
            reasoning=reasoning,
            provider="human",
        )
    )
    session.flush()
    return item, receipt


def update_settings(session: Session, *, hourly_rate: float, review_seconds: int, manual_minutes: dict) -> AppSetting:
    row = ensure_settings(session)
    row.hourly_rate = hourly_rate
    row.review_seconds = review_seconds
    row.manual_minutes = normalize_manual_minutes(manual_minutes)
    session.flush()
    return row


def dashboard(session: Session, provider: ProviderInfo) -> DashboardOut:
    row = ensure_settings(session)
    items = list(session.scalars(select(Item)))
    minutes = normalize_manual_minutes(row.manual_minutes)
    math = compute_savings(items, row.hourly_rate, row.review_seconds, minutes)
    counts: dict[str, int] = math["counts"]  # type: ignore[assignment]
    recent = [
        item
        for item in sorted(items, key=lambda row_item: row_item.reviewed_at or row_item.received_at, reverse=True)
        if item.status == "approved"
    ][:5]
    from app.schemas import CategoryCount, ManualMinutes, RecentSend

    return DashboardOut(
        processed=int(math["processed"]),  # type: ignore[arg-type]
        pending=sum(1 for item in items if item.status == "pending"),
        awaiting_review=sum(1 for item in items if item.status == "ready"),
        approved=sum(1 for item in items if item.status == "approved"),
        rejected=sum(1 for item in items if item.status == "rejected"),
        by_category=[
            CategoryCount(category=category, label=CATEGORY_LABELS[category], count=counts[category])
            for category in CATEGORIES
        ],
        avg_handling_ms=math["avg_handling_ms"],  # type: ignore[arg-type]
        manual_minutes_total=float(math["manual_minutes_total"]),  # type: ignore[arg-type]
        review_minutes_total=float(math["review_minutes_total"]),  # type: ignore[arg-type]
        hours_saved=float(math["hours_saved"]),  # type: ignore[arg-type]
        cost_saved=float(math["cost_saved"]),  # type: ignore[arg-type]
        hourly_rate=row.hourly_rate,
        review_seconds=row.review_seconds,
        manual_minutes=ManualMinutes(**minutes),
        provider=provider,
        recent_sends=[
            RecentSend(
                id=item.id,
                external_ref=item.external_ref,
                subject=item.subject,
                reviewed_at=item.reviewed_at,
                destination=display_destination(
                    recipient=(item.extracted or {}).get("email") or item.sender_email,
                    body=item.final_reply or item.suggested_reply,
                    category=item.category,
                ),
                status=item.status,
            )
            for item in recent
        ],
    )
