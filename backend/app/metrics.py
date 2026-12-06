"""ROI math for the sales dashboard.

Hours saved are a planning estimate: assumed minutes a person would spend
triaging each category, minus a short human review of the agent's draft.
They are not a measured time study.
"""

from __future__ import annotations

from app.models import Item

CATEGORIES = ("new_lead", "support", "invoice", "scheduling", "spam")

CATEGORY_LABELS = {
    "new_lead": "New lead",
    "support": "Support",
    "invoice": "Invoice / billing",
    "scheduling": "Scheduling",
    "spam": "Spam",
}

DEFAULT_MANUAL_MINUTES = {
    "new_lead": 15,
    "support": 10,
    "invoice": 12,
    "scheduling": 8,
    "spam": 2,
}

DEFAULT_HOURLY_RATE = 75.0
DEFAULT_REVIEW_SECONDS = 75


def normalize_manual_minutes(raw: dict | None) -> dict[str, float]:
    source = raw or {}
    minutes: dict[str, float] = {}
    for key, default in DEFAULT_MANUAL_MINUTES.items():
        try:
            value = float(source.get(key, default))
        except (TypeError, ValueError):
            value = float(default)
        minutes[key] = min(180.0, max(0.0, value))
    return minutes


def compute_savings(
    items: list[Item],
    hourly_rate: float,
    review_seconds: int,
    manual_minutes: dict[str, float],
) -> dict[str, float | int | None]:
    """Net hours saved across items the agent has already handled."""
    processed = [item for item in items if item.status != "pending" and item.category in CATEGORIES]
    counts = {category: 0 for category in CATEGORIES}
    handling: list[int] = []
    for item in processed:
        counts[item.category] += 1
        if item.handling_ms is not None:
            handling.append(item.handling_ms)

    manual_total = sum(counts[category] * float(manual_minutes[category]) for category in CATEGORIES)
    review_minutes = (len(processed) * max(0, review_seconds)) / 60.0
    saved_minutes = max(0.0, manual_total - review_minutes)
    hours_saved = round(saved_minutes / 60.0, 2)
    rate = max(0.0, float(hourly_rate))
    avg = (sum(handling) / len(handling)) if handling else None
    return {
        "processed": len(processed),
        "counts": counts,
        "manual_minutes_total": round(manual_total, 2),
        "review_minutes_total": round(review_minutes, 2),
        "hours_saved": hours_saved,
        "cost_saved": round(hours_saved * rate, 2),
        "avg_handling_ms": round(avg, 1) if avg is not None else None,
    }
