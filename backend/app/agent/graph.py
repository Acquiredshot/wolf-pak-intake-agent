"""LangGraph intake pipeline: ingest → classify → extract → route → draft.

Each node appends an audit event. A live model, when one is configured, is
asked once at classify time. Later nodes still apply the shop's routing and
safety rules, and any failed model call drops that item onto the rules engine.
"""

from __future__ import annotations

import operator
import time
import warnings
from typing import Annotated, TypedDict

warnings.filterwarnings("ignore", message="The default value of `allowed_objects`")

from langgraph.graph import END, StateGraph

from app.agent import rules
from app.agent.prompts import SYSTEM_PROMPT, render_user
from app.llm.providers import ModelClient, resolve_provider
from app.pdfutil import extract_pdf_text

URGENCIES = {"low", "medium", "high", "critical"}


class IntakeState(TypedDict, total=False):
    subject: str
    body: str
    source: str
    pdf_path: str | None
    pdf_name: str | None
    sender_name: str | None
    sender_email: str | None
    category: str
    confidence: float
    urgency: str
    extracted: dict
    queue: str
    suggested_reply: str
    next_action: str
    model_payload: dict | None
    model_error: str | None
    trace: Annotated[list[dict], operator.add]


def build_graph(client: ModelClient | None | str = "auto"):
    resolved = resolve_provider().client if client == "auto" else client

    def ingest(state: IntakeState) -> dict:
        body = state.get("body") or ""
        used_pdf = False
        pdf_path = state.get("pdf_path")
        if pdf_path:
            try:
                extracted = extract_pdf_text(pdf_path)
            except Exception as exc:  # noqa: BLE001 — surface the failure in the audit trail
                extracted = ""
                body = body or f"(PDF could not be read: {exc})"
            if extracted and ("amount" in extracted.lower() or "invoice" in extracted.lower() or len(extracted) > 80):
                body = extracted
                used_pdf = True
        decision, reasoning = rules.ingest_note(
            source=state.get("source") or "email",
            pdf_name=state.get("pdf_name"),
            used_pdf=used_pdf,
            character_count=len(body),
        )
        return {"body": body, "trace": [_event("ingest", decision, reasoning, "system")]}

    def classify(state: IntakeState) -> dict:
        payload = None
        error = None
        active = resolved
        if active is not None:
            try:
                raw = active.complete_json(
                    SYSTEM_PROMPT,
                    render_user(
                        source=state.get("source") or "email",
                        subject=state.get("subject") or "",
                        body=state.get("body") or "",
                        sender_name=state.get("sender_name"),
                        sender_email=state.get("sender_email"),
                    ),
                )
                payload = _validate_payload(raw)
            except Exception as exc:  # noqa: BLE001 — fall back item-by-item
                error = str(exc).splitlines()[0][:280]
                payload = None
        if payload:
            reasoning = str(payload["reasoning"].get("classify") or "Model classified the message.")
            provider = active.name if active else "fallback"
            return {
                "category": payload["category"],
                "confidence": payload["confidence"],
                "urgency": payload["urgency"],
                "model_payload": payload,
                "model_error": None,
                "trace": [_event("classify", rules.CATEGORY_LABELS[payload["category"]], reasoning, provider)],
            }
        result = rules.classify(state.get("subject") or "", state.get("body") or "", state.get("source") or "email")
        reasoning = result.reasoning
        if error:
            reasoning = f"Model call failed ({error}). {reasoning}"
        elif active is None:
            reasoning = f"Deterministic rules (no live model on this run). {reasoning}"
        return {
            "category": result.category,
            "confidence": result.confidence,
            "urgency": result.urgency,
            "model_payload": None,
            "model_error": error,
            "trace": [_event("classify", rules.CATEGORY_LABELS[result.category], reasoning, "fallback")],
        }

    def extract(state: IntakeState) -> dict:
        base = rules.extract_fields(
            state.get("subject") or "",
            state.get("body") or "",
            state.get("sender_name"),
            state.get("sender_email"),
        )
        payload = state.get("model_payload") or None
        provider = "fallback"
        reasoning = base.reasoning
        fields = dict(base.fields)
        if payload:
            provider = (resolved.name if resolved else "fallback")
            model_fields = payload.get("extracted") or {}
            for key, value in model_fields.items():
                if key in fields and value not in (None, ""):
                    fields[key] = value
            model_reason = str((payload.get("reasoning") or {}).get("extract") or "").strip()
            reasoning = model_reason or "Model extracted the structured fields."
            filled = [
                key
                for key, value in base.fields.items()
                if fields.get(key) == value and value not in (None, "") and not model_fields.get(key)
            ]
            if filled:
                reasoning += " Rules filled blanks: " + ", ".join(filled) + "."
        if not fields.get("name") and state.get("sender_name"):
            fields["name"] = state["sender_name"]
        if not fields.get("email") and state.get("sender_email"):
            fields["email"] = state["sender_email"]
        return {
            "extracted": fields,
            "trace": [_event("extract", _extract_decision(fields), reasoning, provider)],
        }

    def route(state: IntakeState) -> dict:
        queue, reasoning = rules.route(state.get("category") or "support")
        return {"queue": queue, "trace": [_event("route", queue, reasoning, "policy")]}

    def draft(state: IntakeState) -> dict:
        category = state.get("category") or "support"
        fields = state.get("extracted") or {}
        urgency = state.get("urgency") or "medium"
        body = state.get("body") or ""
        fallback_reply, fallback_action, fallback_reason = rules.draft(category, fields, urgency, body)
        payload = state.get("model_payload") or None
        provider = "fallback"
        reply, action, reasoning = fallback_reply, fallback_action, fallback_reason
        if payload and category != "spam":
            model_reply = str(payload.get("suggested_reply") or "").strip()
            model_action = str(payload.get("next_action") or "").strip()
            if model_reply:
                reply = rules.apply_safety_policy(model_reply[:2500], body)
                action = model_action or fallback_action
                provider = resolved.name if resolved else "fallback"
                model_reason = str((payload.get("reasoning") or {}).get("draft") or "").strip()
                reasoning = model_reason or "Model drafted the reply."
                if reply != model_reply:
                    reasoning += " Safety policy prepended a gas / CO warning."
        if category == "spam":
            reply, action, policy = rules.draft("spam", fields, urgency, body)
            reasoning = policy
            if payload:
                reasoning += " Model text was discarded for this category."
            provider = "policy"
        decision = "Archive recommended" if category == "spam" else (
            "Internal note" if reply.startswith("Internal note") else "Reply drafted"
        )
        return {
            "suggested_reply": reply,
            "next_action": action,
            "trace": [_event("draft", decision, reasoning, provider)],
        }

    graph = StateGraph(IntakeState)
    graph.add_node("ingest", ingest)
    graph.add_node("classify", classify)
    graph.add_node("extract", extract)
    graph.add_node("route", route)
    graph.add_node("draft", draft)
    graph.set_entry_point("ingest")
    graph.add_edge("ingest", "classify")
    graph.add_edge("classify", "extract")
    graph.add_edge("extract", "route")
    graph.add_edge("route", "draft")
    graph.add_edge("draft", END)
    return graph.compile()


def run_intake(
    *,
    subject: str,
    body: str,
    source: str,
    pdf_path: str | None = None,
    pdf_name: str | None = None,
    sender_name: str | None = None,
    sender_email: str | None = None,
    client: ModelClient | None | str = "auto",
) -> dict:
    started = time.perf_counter()
    result = build_graph(client).invoke(
        {
            "subject": subject,
            "body": body,
            "source": source,
            "pdf_path": pdf_path,
            "pdf_name": pdf_name,
            "sender_name": sender_name,
            "sender_email": sender_email,
            "trace": [],
        }
    )
    elapsed = int((time.perf_counter() - started) * 1000)
    result["handling_ms"] = max(1, elapsed)
    return result


def _validate_payload(raw: dict) -> dict:
    category = str(raw.get("category") or "").strip()
    if category not in rules.CATEGORIES:
        raise ValueError(f"model category '{category}' is not in the queue map")
    urgency = str(raw.get("urgency") or "medium").strip().lower()
    if urgency not in URGENCIES:
        urgency = "medium"
    try:
        confidence = float(raw.get("confidence") if raw.get("confidence") is not None else 0.6)
    except (TypeError, ValueError):
        confidence = 0.6
    confidence = min(0.99, max(0.0, confidence))
    extracted_raw = raw.get("extracted") if isinstance(raw.get("extracted"), dict) else {}
    extracted = {
        "name": _opt_str(extracted_raw.get("name")),
        "email": _opt_str(extracted_raw.get("email")),
        "phone": _opt_str(extracted_raw.get("phone")),
        "company": _opt_str(extracted_raw.get("company")),
        "amount": _opt_amount(extracted_raw.get("amount")),
        "due_date": _opt_str(extracted_raw.get("due_date")),
        "requested_service": _opt_str(extracted_raw.get("requested_service")),
        "location": _opt_str(extracted_raw.get("location")),
    }
    reasoning_raw = raw.get("reasoning") if isinstance(raw.get("reasoning"), dict) else {}
    return {
        "category": category,
        "confidence": round(confidence, 2),
        "urgency": urgency,
        "extracted": extracted,
        "suggested_reply": str(raw.get("suggested_reply") or "").strip(),
        "next_action": str(raw.get("next_action") or "").strip(),
        "reasoning": {
            "classify": str(reasoning_raw.get("classify") or "").strip(),
            "extract": str(reasoning_raw.get("extract") or "").strip(),
            "draft": str(reasoning_raw.get("draft") or "").strip(),
        },
    }


def _opt_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"null", "none", "n/a"}:
        return None
    return text


def _opt_amount(value: object) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    text = str(value).replace("$", "").replace(",", "").strip()
    try:
        return round(float(text), 2)
    except ValueError:
        return None


def _extract_decision(fields: dict) -> str:
    present = [key for key, value in fields.items() if value not in (None, "")]
    if not present:
        return "No fields found"
    return "Fields captured: " + ", ".join(present)


def _event(step: str, decision: str, reasoning: str, provider: str) -> dict:
    return {
        "step": step,
        "decision": decision[:120],
        "reasoning": reasoning.strip(),
        "provider": provider,
    }
