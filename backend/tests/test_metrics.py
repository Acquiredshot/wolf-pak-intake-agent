"""ROI arithmetic used by the sales panel."""

from app.metrics import DEFAULT_MANUAL_MINUTES, compute_savings


class _Item:
    def __init__(self, status: str, category: str, handling_ms: int | None = 10) -> None:
        self.status = status
        self.category = category
        self.handling_ms = handling_ms


def test_savings_subtract_human_review_and_ignore_pending():
    items = [
        _Item("ready", "new_lead", 20),
        _Item("approved", "new_lead", 40),
        _Item("ready", "spam", 5),
        _Item("pending", "support", None),
    ]
    result = compute_savings(items, hourly_rate=100, review_seconds=75, manual_minutes=dict(DEFAULT_MANUAL_MINUTES))
    # 15+15+2 = 32 manual minutes. Review 75s * 3 = 3.75 minutes. Saved 28.25 min.
    assert result["processed"] == 3
    assert result["manual_minutes_total"] == 32
    assert result["review_minutes_total"] == 3.75
    assert result["hours_saved"] == 0.47
    assert result["cost_saved"] == 47.0
    assert result["avg_handling_ms"] == 21.7


def test_savings_never_go_negative():
    items = [_Item("ready", "spam")]
    minutes = dict(DEFAULT_MANUAL_MINUTES)
    minutes["spam"] = 0
    result = compute_savings(items, hourly_rate=75, review_seconds=600, manual_minutes=minutes)
    assert result["hours_saved"] == 0
    assert result["cost_saved"] == 0
