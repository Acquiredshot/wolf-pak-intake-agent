"""HTTP routes for the intake demo."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import __version__
from app.database import get_session
from app.llm.providers import resolve_provider
from app.models import AuditEvent, Item
from app.schemas import (
    AuditOut,
    DashboardOut,
    HealthOut,
    ItemOut,
    ProviderInfo,
    ReviewIn,
    ReviewOut,
    SettingsIn,
)
from app.seed import reset_demo
from app.services import IntakeError, dashboard, ensure_settings, process_item, review_item, update_settings

router = APIRouter(prefix="/api")


def current_provider() -> ProviderInfo:
    status = resolve_provider()
    return ProviderInfo(
        configured=status.configured,
        active=status.active,
        model=status.model,
        detail=status.detail,
    )


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(ok=True, service="wolf-pak-intake-agent", version=__version__, provider=current_provider())


@router.get("/items", response_model=list[ItemOut])
def list_items(
    status: str | None = None,
    category: str | None = None,
    session: Session = Depends(get_session),
) -> list[Item]:
    stmt = select(Item).order_by(Item.received_at.desc())
    if status:
        stmt = stmt.where(Item.status == status)
    if category:
        stmt = stmt.where(Item.category == category)
    return list(session.scalars(stmt))


@router.get("/items/{item_id}", response_model=ItemOut)
def get_item(item_id: int, session: Session = Depends(get_session)) -> Item:
    item = session.get(Item, item_id)
    if item is None:
        raise IntakeError("Item not found.", 404)
    return item


@router.post("/items/{item_id}/process", response_model=ItemOut)
def process(item_id: int, session: Session = Depends(get_session)) -> Item:
    return process_item(session, item_id)


@router.post("/items/{item_id}/review", response_model=ReviewOut)
def review(item_id: int, payload: ReviewIn, session: Session = Depends(get_session)) -> ReviewOut:
    item, receipt = review_item(
        session,
        item_id,
        action=payload.action,
        reply=payload.reply,
        note=payload.note,
    )
    return ReviewOut(item=ItemOut.model_validate(item), receipt=receipt)


@router.get("/audit", response_model=list[AuditOut])
def audit(
    item_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[AuditOut]:
    stmt = select(AuditEvent, Item).join(Item, AuditEvent.item_id == Item.id).order_by(AuditEvent.id.desc())
    if item_id is not None:
        stmt = stmt.where(AuditEvent.item_id == item_id)
    rows = session.execute(stmt).all()
    return [
        AuditOut(
            id=event.id,
            item_id=event.item_id,
            step=event.step,
            decision=event.decision,
            reasoning=event.reasoning,
            provider=event.provider,
            created_at=event.created_at,
            item_ref=item.external_ref,
            item_subject=item.subject,
        )
        for event, item in rows
    ]


@router.get("/dashboard", response_model=DashboardOut)
def get_dashboard(session: Session = Depends(get_session)) -> DashboardOut:
    return dashboard(session, current_provider())


@router.put("/settings", response_model=DashboardOut)
def put_settings(payload: SettingsIn, session: Session = Depends(get_session)) -> DashboardOut:
    update_settings(
        session,
        hourly_rate=payload.hourly_rate,
        review_seconds=payload.review_seconds,
        manual_minutes=payload.manual_minutes.model_dump(),
    )
    return dashboard(session, current_provider())


@router.post("/demo/reset", status_code=204)
def reset(session: Session = Depends(get_session)) -> Response:
    ensure_settings(session)
    reset_demo(session)
    return Response(status_code=204)
