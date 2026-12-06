"""API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["new_lead", "support", "invoice", "scheduling", "spam"]
Source = Literal["email", "web_form", "invoice"]
Status = Literal["pending", "ready", "approved", "rejected"]
Urgency = Literal["low", "medium", "high", "critical"]


class ExtractedFields(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    company: str | None = None
    amount: float | None = None
    due_date: str | None = None
    requested_service: str | None = None
    location: str | None = None


class ItemOut(BaseModel):
    id: int
    external_ref: str
    source: str
    subject: str
    body: str
    pdf_name: str | None
    sender_name: str | None
    sender_email: str | None
    received_at: datetime
    status: str
    category: str | None
    confidence: float | None
    urgency: str | None
    extracted: ExtractedFields | None
    queue: str | None
    suggested_reply: str | None
    next_action: str | None
    final_reply: str | None
    handling_ms: int | None
    highlight: bool
    reviewer_note: str | None
    reviewed_at: datetime | None

    model_config = {"from_attributes": True}


class AuditOut(BaseModel):
    id: int
    item_id: int
    step: str
    decision: str
    reasoning: str
    provider: str
    created_at: datetime
    item_ref: str | None = None
    item_subject: str | None = None


class ReviewIn(BaseModel):
    action: Literal["approve", "reject"]
    reply: str | None = None
    note: str | None = None


class ReviewOut(BaseModel):
    item: ItemOut
    receipt: str


class ManualMinutes(BaseModel):
    new_lead: float = Field(ge=0, le=180)
    support: float = Field(ge=0, le=180)
    invoice: float = Field(ge=0, le=180)
    scheduling: float = Field(ge=0, le=180)
    spam: float = Field(ge=0, le=180)


class SettingsIn(BaseModel):
    hourly_rate: float = Field(ge=0, le=1000)
    review_seconds: int = Field(ge=0, le=3600)
    manual_minutes: ManualMinutes


class CategoryCount(BaseModel):
    category: Category
    label: str
    count: int


class RecentSend(BaseModel):
    id: int
    external_ref: str
    subject: str
    reviewed_at: datetime | None
    destination: str
    status: str


class ProviderInfo(BaseModel):
    configured: str
    active: str
    model: str | None
    detail: str


class DashboardOut(BaseModel):
    processed: int
    pending: int
    awaiting_review: int
    approved: int
    rejected: int
    by_category: list[CategoryCount]
    avg_handling_ms: float | None
    manual_minutes_total: float
    review_minutes_total: float
    hours_saved: float
    cost_saved: float
    hourly_rate: float
    review_seconds: int
    manual_minutes: ManualMinutes
    provider: ProviderInfo
    recent_sends: list[RecentSend]


class HealthOut(BaseModel):
    ok: bool
    service: str
    version: str
    provider: ProviderInfo
