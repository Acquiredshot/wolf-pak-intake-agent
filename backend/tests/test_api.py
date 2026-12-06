"""API flow: seed, classify, review, dashboard, and a safe provider fallback."""

import pytest
from fastapi.testclient import TestClient

from app.config import reset_settings
from app.database import reset_engine
from app.seed import SEED_SPECS


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "intake.db"))
    monkeypatch.setenv("LLM_PROVIDER", "fallback")
    reset_settings()
    reset_engine()
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client
    reset_engine()
    reset_settings()


def test_health_runs_with_no_key_and_leaks_no_secrets(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["provider"]["active"] == "fallback"
    blob = response.text.lower()
    assert "api_key" not in blob
    assert "sk-" not in blob


def test_seed_covers_the_inbox_and_leaves_a_live_queue(client):
    items = client.get("/api/items").json()
    assert len(items) == len(SEED_SPECS)
    by_ref = {item["external_ref"]: item for item in items}
    pending = [item for item in items if item["status"] == "pending"]
    assert len(pending) == 8
    hero = by_ref["LC-3124"]
    assert hero["highlight"] is True
    assert hero["status"] == "pending"
    assert by_ref["LC-3101"]["status"] == "approved"
    assert by_ref["LC-3102"]["status"] == "rejected"
    ready = [item for item in items if item["status"] == "ready"]
    assert ready
    assert all(item["queue"] for item in ready)
    assert all(item["suggested_reply"] for item in ready)


def test_process_hero_then_edit_and_approve_is_simulated(client):
    hero = next(item for item in client.get("/api/items").json() if item["external_ref"] == "LC-3124")
    processed = client.post(f"/api/items/{hero['id']}/process")
    assert processed.status_code == 200
    body = processed.json()
    assert body["category"] == "support"
    assert body["urgency"] == "critical"
    assert body["queue"] == "Service desk"
    assert body["extracted"]["name"] == "Derek Holcomb"
    assert body["extracted"]["phone"] == "(616) 555-0172"
    assert body["status"] == "ready"
    assert "Derek" in body["suggested_reply"]

    again = client.post(f"/api/items/{hero['id']}/process")
    assert again.status_code == 409

    edited = body["suggested_reply"].replace("Thanks for contacting", "Thanks for calling")
    review = client.post(
        f"/api/items/{hero['id']}/review",
        json={"action": "approve", "reply": edited, "note": "Called Derek first."},
    )
    assert review.status_code == 200
    receipt = review.json()
    assert receipt["item"]["status"] == "approved"
    assert "simulated" in receipt["receipt"].lower()
    assert "derek.holcomb@example.com" in receipt["receipt"]
    assert "nothing" not in receipt["receipt"].lower() or "no email left" in receipt["receipt"].lower()

    events = client.get("/api/audit", params={"item_id": hero["id"]}).json()
    steps = [event["step"] for event in reversed(events)]
    assert steps[:5] == ["ingest", "classify", "extract", "route", "draft"]
    assert steps[-1] == "review"
    assert events[0]["decision"] == "approved_with_edits"
    assert events[0]["provider"] == "human"
    assert "Called Derek" in events[0]["reasoning"]


def test_reject_sends_nothing(client):
    item = next(row for row in client.get("/api/items").json() if row["external_ref"] == "LC-3128")
    processed = client.post(f"/api/items/{item['id']}/process").json()
    assert processed["category"] == "spam"
    review = client.post(
        f"/api/items/{item['id']}/review",
        json={"action": "reject", "note": "Keep it for the owner to see."},
    )
    assert review.status_code == 200
    assert review.json()["item"]["status"] == "rejected"
    assert "nothing was sent" in review.json()["receipt"].lower()


def test_dashboard_math_and_rate_edit(client):
    dash = client.get("/api/dashboard").json()
    assert dash["pending"] == 8
    assert dash["processed"] == len(SEED_SPECS) - 8
    assert dash["approved"] >= 1
    assert dash["rejected"] >= 1
    manual = dash["manual_minutes_total"]
    review = dash["review_minutes_total"]
    assert dash["hours_saved"] == round(max(0, manual - review) / 60, 2)
    assert dash["cost_saved"] == round(dash["hours_saved"] * dash["hourly_rate"], 2)
    assert dash["hourly_rate"] == 75
    assert sum(row["count"] for row in dash["by_category"]) == dash["processed"]

    updated = client.put(
        "/api/settings",
        json={
            "hourly_rate": 120,
            "review_seconds": dash["review_seconds"],
            "manual_minutes": dash["manual_minutes"],
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["hourly_rate"] == 120
    assert body["cost_saved"] == round(body["hours_saved"] * 120, 2)
    assert body["hours_saved"] == dash["hours_saved"]


def test_missing_openai_key_stays_on_fallback(client, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    reset_settings()
    response = client.get("/api/health")
    assert response.status_code == 200
    provider = response.json()["provider"]
    assert provider["configured"] == "openai"
    assert provider["active"] == "fallback"
    assert "OPENAI_API_KEY" in provider["detail"]


def test_reset_restores_the_walkthrough_item(client):
    hero = next(item for item in client.get("/api/items").json() if item["external_ref"] == "LC-3124")
    client.post(f"/api/items/{hero['id']}/process")
    response = client.post("/api/demo/reset")
    assert response.status_code == 204
    items = client.get("/api/items").json()
    assert len(items) == len(SEED_SPECS)
    restored = next(item for item in items if item["external_ref"] == "LC-3124")
    assert restored["status"] == "pending"
    assert restored["highlight"] is True
