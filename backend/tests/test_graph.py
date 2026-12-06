"""The LangGraph path, including model failure and policy overrides."""

from app.agent.graph import build_graph, run_intake
from app.pdfutil import extract_pdf_text, make_single_page_pdf


class _FakeModel:
    def __init__(self, payload=None, explode: bool = False) -> None:
        self.name = "fake"
        self.model = "fake-1"
        self.payload = payload
        self.explode = explode
        self.calls = 0

    def complete_json(self, system: str, user: str) -> dict:
        self.calls += 1
        if self.explode:
            raise RuntimeError("connection timed out")
        return self.payload


def test_graph_runs_the_five_steps_in_order():
    compiled = build_graph(client=None)
    names = set(compiled.get_graph().nodes)
    assert {"ingest", "classify", "extract", "route", "draft"} <= names
    result = run_intake(
        subject="No heat in Ada — house is 58 and dropping",
        body=(
            "From: Derek Holcomb <derek.holcomb@example.com>\n"
            "We have no heat in Ada, MI. My name is Derek Holcomb. "
            "Phone: (616) 555-0172. The furnace is dead."
        ),
        source="email",
        sender_name="Derek Holcomb",
        sender_email="derek.holcomb@example.com",
        client=None,
    )
    assert [event["step"] for event in result["trace"]] == [
        "ingest",
        "classify",
        "extract",
        "route",
        "draft",
    ]
    assert result["category"] == "support"
    assert result["urgency"] == "critical"
    assert result["queue"] == "Service desk"
    assert result["extracted"]["name"] == "Derek Holcomb"
    assert result["extracted"]["phone"] == "(616) 555-0172"
    assert "Derek" in result["suggested_reply"]
    assert result["handling_ms"] >= 1
    assert all(event["provider"] == "fallback" or event["provider"] in {"system", "policy"} for event in result["trace"])


def test_invalid_model_output_falls_back_and_is_audited():
    model = _FakeModel(payload={"category": "newsletter", "suggested_reply": "hi"})
    result = run_intake(
        subject="SEO services for your HVAC website",
        body="We offer SEO services and a web design package. Unsubscribe.",
        source="email",
        client=model,
    )
    assert model.calls == 1
    assert result["category"] == "spam"
    classify = next(event for event in result["trace"] if event["step"] == "classify")
    assert classify["provider"] == "fallback"
    assert "Model call failed" in classify["reasoning"]
    assert result["suggested_reply"].lower().startswith("no reply")


def test_model_timeout_uses_rules():
    model = _FakeModel(explode=True)
    result = run_intake(
        subject="Need to reschedule Thursday's tune-up",
        body="Please reschedule my tune-up. My name is Helen Park. Holland, MI.",
        source="email",
        client=model,
    )
    assert result["category"] == "scheduling"
    assert result["queue"] == "Scheduling"
    assert "timed out" in result["trace"][1]["reasoning"]


def test_valid_model_draft_still_gets_safety_and_fixed_route():
    model = _FakeModel(
        payload={
            "category": "support",
            "confidence": 0.91,
            "urgency": "critical",
            "extracted": {
                "name": "June Patel",
                "email": None,
                "phone": "(616) 555-0199",
                "company": None,
                "amount": None,
                "due_date": None,
                "requested_service": "Furnace",
                "location": "Grand Rapids, MI",
            },
            "suggested_reply": "Hi June, we will be right over.",
            "next_action": "Dispatch.",
            "reasoning": {
                "classify": "Gas odor is an emergency.",
                "extract": "Name and phone were in the email.",
                "draft": "Short dispatch note.",
            },
        }
    )
    result = run_intake(
        subject="Smell gas",
        body="I smell gas near the furnace. My name is June Patel. Phone: (616) 555-0199.",
        source="email",
        client=model,
    )
    assert result["queue"] == "Service desk"
    route = next(event for event in result["trace"] if event["step"] == "route")
    assert route["provider"] == "policy"
    assert result["suggested_reply"].startswith("If you smell gas")
    assert "we will be right over" in result["suggested_reply"]
    assert model.calls == 1


def test_spam_model_reply_is_discarded():
    model = _FakeModel(
        payload={
            "category": "spam",
            "confidence": 0.8,
            "urgency": "low",
            "extracted": {},
            "suggested_reply": "Thanks for reaching out, our SEO team will reply.",
            "next_action": "Reply warmly.",
            "reasoning": {"classify": "Sales pitch.", "extract": "None.", "draft": "Be nice."},
        }
    )
    result = run_intake(
        subject="Guest post",
        body="Please publish our guest post about cryptocurrency.",
        source="email",
        client=model,
    )
    assert "SEO team" not in result["suggested_reply"]
    assert result["suggested_reply"].lower().startswith("no reply")
    draft = next(event for event in result["trace"] if event["step"] == "draft")
    assert draft["provider"] == "policy"


def test_pdf_round_trip_feeds_the_graph(tmp_path):
    lines = [
        "Vendor: Grand River Supply Co.",
        "Invoice: GR-88421",
        "Due date: December 20, 2026",
        "Amount due: $1,142.68",
        "Remit to: accounts@grandriversupply.example",
    ]
    path = tmp_path / "GR-88421.pdf"
    path.write_bytes(make_single_page_pdf(lines))
    extracted = extract_pdf_text(path)
    assert "1,142.68" in extracted or "1142.68" in extracted
    result = run_intake(
        subject="Invoice GR-88421",
        body="",
        source="invoice",
        pdf_path=str(path),
        pdf_name="GR-88421.pdf",
        client=None,
    )
    assert result["category"] == "invoice"
    assert result["extracted"]["amount"] == 1142.68
    assert result["extracted"]["company"] == "Grand River Supply Co."
    assert result["queue"] == "Billing"
    assert result["suggested_reply"].startswith("Internal note")
    ingest = result["trace"][0]
    assert "GR-88421.pdf" in ingest["decision"] or "GR-88421.pdf" in ingest["reasoning"]
