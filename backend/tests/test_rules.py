"""Classification, extraction, and draft policy."""

from app.agent import rules
from app.seed import SEED_SPECS


def _text(spec: dict) -> str:
    if spec.get("body"):
        return spec["body"]
    return "\n".join(spec["pdf_lines"])


def test_every_seeded_message_classifies_as_labeled():
    assert len(SEED_SPECS) >= 30
    counts: dict[str, int] = {}
    for spec in SEED_SPECS:
        result = rules.classify(spec["subject"], _text(spec), spec["source"])
        assert result.category == spec["expect_category"], spec["subject"]
        assert result.urgency == spec["expect_urgency"], spec["subject"]
        counts[result.category] = counts.get(result.category, 0) + 1
    assert set(counts) == {"new_lead", "support", "invoice", "scheduling", "spam"}
    assert all(count >= 4 for count in counts.values())


def test_seeded_invoice_amounts_and_dates():
    for spec in SEED_SPECS:
        if "expect_amount" not in spec:
            continue
        fields = rules.extract_fields(spec["subject"], _text(spec), spec.get("sender_name"), spec.get("sender_email")).fields
        assert fields["amount"] == spec["expect_amount"], spec["subject"]
        if spec["source"] == "invoice":
            assert fields["due_date"]
            assert fields["company"]


def test_web_form_contact_fields():
    spec = next(item for item in SEED_SPECS if item["ref"] == "LC-3125")
    fields = rules.extract_fields(spec["subject"], spec["body"]).fields
    assert fields["name"] == "Priya Shah"
    assert fields["email"] == "priya.shah@example.com"
    assert fields["phone"] == "(616) 555-0133"
    assert fields["company"] == "Shah Household"
    assert fields["requested_service"] == "Furnace replacement"
    assert "East Grand Rapids" in (fields["location"] or "")


def test_gas_smell_is_critical_and_draft_leads_with_safety():
    subject = "Smell gas by the furnace"
    body = "My name is June Patel. I smell gas near the furnace in Grand Rapids, MI. Phone: (616) 555-0199."
    result = rules.classify(subject, body, "email")
    assert result.category == "support"
    assert result.urgency == "critical"
    fields = rules.extract_fields(subject, body).fields
    reply, action, _reasoning = rules.draft(result.category, fields, result.urgency, f"{subject}\n{body}")
    assert reply.startswith("If you smell gas")
    assert "911" in reply
    assert "now" in action.lower() or "call" in action.lower()


def test_spam_draft_does_not_engage():
    reply, action, reasoning = rules.draft("spam", {}, "low", "seo services and backlinks")
    assert reply.lower().startswith("no reply")
    assert "do not reply" in action.lower()
    assert "quarantine" in reasoning.lower()


def test_vendor_bill_is_an_internal_note():
    body = "Vendor: Mitten Sheet Metal\nAmount due: $860.00\nDue date: December 28, 2026\nRemit to: ar@mittensheetmetal.example"
    fields = rules.extract_fields("Invoice", body).fields
    reply, action, _reasoning = rules.draft("invoice", fields, "medium", body)
    assert reply.startswith("Internal note")
    assert "$860.00" in reply
    assert "do not send" in reply.lower()
    assert "schedule payment" in action.lower()


def test_archive_and_internal_notes_are_not_described_as_sends():
    from app.delivery import deliver_approved_reply, display_destination

    archive = deliver_approved_reply(
        recipient="offers@leadwell.example",
        body="No reply recommended.\n\nArchive it.",
        category="spam",
    )
    assert "nothing sent" in archive.lower()
    assert display_destination(recipient="offers@leadwell.example", body=archive, category="spam") == "Archived · not sent"

    note = deliver_approved_reply(
        recipient="ar@mittensheetmetal.example",
        body="Internal note — do not send this to a customer.",
        category="invoice",
    )
    assert "accounts payable" in note.lower()
    assert "logged as sent" not in note.lower()
    assert display_destination(recipient="ar@mittensheetmetal.example", body="Internal note — do not send", category="invoice") == (
        "Logged for accounts payable"
    )


def test_queues_are_a_fixed_map():
    assert rules.route("new_lead")[0] == "Sales"
    assert rules.route("support")[0] == "Service desk"
    assert rules.route("invoice")[0] == "Billing"
    assert rules.route("scheduling")[0] == "Scheduling"
    assert rules.route("spam")[0] == "Quarantine"
    reasoning = rules.route("invoice")[1].lower()
    assert "business rule" in reasoning
