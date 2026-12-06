"""Deterministic classify / extract / route / draft path.

This is the demo engine when no model is configured, and the safety net when a
model call fails. Routing rules live here on purpose: a buyer can read them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

CATEGORIES = ("new_lead", "support", "invoice", "scheduling", "spam")

CATEGORY_LABELS = {
    "new_lead": "New lead",
    "support": "Support",
    "invoice": "Invoice / billing",
    "scheduling": "Scheduling",
    "spam": "Spam",
}

QUEUE_BY_CATEGORY = {
    "new_lead": "Sales",
    "support": "Service desk",
    "invoice": "Billing",
    "scheduling": "Scheduling",
    "spam": "Quarantine",
}

# (phrase, category, weight). Short tokens use word boundaries.
_SIGNALS: tuple[tuple[str, str, int], ...] = (
    ("search engine optimization", "spam", 6),
    ("increase your ranking", "spam", 6),
    ("web design package", "spam", 5),
    ("exclusive hvac leads", "spam", 6),
    ("buy hvac leads", "spam", 6),
    ("seo services", "spam", 6),
    ("merchant services", "spam", 5),
    ("business loan", "spam", 5),
    ("cryptocurrency", "spam", 5),
    ("guest post", "spam", 5),
    ("backlink", "spam", 5),
    ("bitcoin", "spam", 4),
    ("seo", "spam", 4),
    ("unsubscribe", "spam", 2),
    ("amount due", "invoice", 6),
    ("balance due", "invoice", 4),
    ("past due", "invoice", 5),
    ("duplicate charge", "invoice", 6),
    ("charged my card", "invoice", 4),
    ("did my payment", "invoice", 5),
    ("payment post", "invoice", 5),
    ("remit to", "invoice", 4),
    ("net 30", "invoice", 3),
    ("invoice", "invoice", 4),
    ("carbon monoxide", "support", 7),
    ("smell gas", "support", 7),
    ("gas smell", "support", 7),
    ("no heat", "support", 6),
    ("no cooling", "support", 6),
    ("no cool", "support", 5),
    ("not heating", "support", 5),
    ("not cooling", "support", 5),
    ("blowing cold", "support", 5),
    ("burning smell", "support", 5),
    ("water leak", "support", 5),
    ("thermostat is blank", "support", 5),
    ("thermostat blank", "support", 5),
    ("short cycling", "support", 4),
    ("strange noise", "support", 4),
    ("uneven temperature", "support", 4),
    ("stopped working", "support", 4),
    ("not working", "support", 4),
    ("isn't working", "support", 4),
    ("is not working", "support", 4),
    ("leaking", "support", 4),
    ("filter size", "support", 4),
    ("maintenance plan", "support", 4),
    ("what is included", "support", 3),
    ("warranty", "support", 3),
    ("reschedule", "scheduling", 6),
    ("move the install", "scheduling", 5),
    ("move my appointment", "scheduling", 5),
    ("are you coming", "scheduling", 5),
    ("arrival window", "scheduling", 5),
    ("first maintenance", "scheduling", 4),
    ("maintenance visit", "scheduling", 4),
    ("confirm tomorrow", "scheduling", 4),
    ("schedule our", "scheduling", 3),
    ("schedule a", "scheduling", 3),
    ("tune-up", "scheduling", 3),
    ("tune up", "scheduling", 3),
    ("appointment", "scheduling", 2),
    ("request a quote", "new_lead", 5),
    ("heat pump quote", "new_lead", 5),
    ("furnace replacement", "new_lead", 5),
    ("new construction", "new_lead", 5),
    ("new furnace", "new_lead", 4),
    ("quote", "new_lead", 4),
    ("replacement", "new_lead", 3),
    ("estimate", "new_lead", 3),
    ("how much", "new_lead", 3),
    ("interested in", "new_lead", 3),
    ("mini-split", "new_lead", 3),
    ("rooftop", "new_lead", 3),
    ("looking for", "new_lead", 2),
    ("proposal", "new_lead", 3),
    ("deposit", "new_lead", 2),
    ("install", "new_lead", 2),
    ("bid", "new_lead", 3),
)

_SERVICES: tuple[tuple[str, str], ...] = (
    ("heat pump", "Heat pump"),
    ("mini-split", "Ductless mini-split"),
    ("ductless", "Ductless mini-split"),
    ("furnace", "Furnace"),
    ("boiler", "Boiler"),
    ("rooftop", "Rooftop unit"),
    ("rtu", "Rooftop unit"),
    ("thermostat", "Thermostat"),
    ("air handler", "Air handler"),
    ("water heater", "Water heater"),
    ("tune-up", "Maintenance tune-up"),
    ("tune up", "Maintenance tune-up"),
    ("maintenance", "Maintenance"),
    ("air conditioner", "Air conditioner"),
    ("filter", "Filter"),
    ("duct", "Ductwork"),
)

_EMAIL_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)
_PHONE_RE = re.compile(r"(?:\+1[\s.\-]?)?\(?\d{3}\)?[\s.\-]\d{3}[\s.\-]\d{4}")
_MONEY_RE = re.compile(r"\$\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{2}))?")
_DUE_RE = re.compile(
    r"due(?:\s+date)?[:\s]+([A-Za-z]+\s+\d{1,2},\s+\d{4}|\d{1,2}/\d{1,2}/\d{2,4})",
    re.I,
)
_LABELED_AMOUNT = re.compile(
    r"(?:amount due|balance due|total due|total)[:\s]*\$?\s*([\d,]+\.\d{2})",
    re.I,
)
_LINE = {
    "name": re.compile(r"^Name:\s*(.+)$", re.I | re.M),
    "company": re.compile(r"^(?:Company|Vendor):\s*(.+)$", re.I | re.M),
    "address": re.compile(r"^Address:\s*(.+)$", re.I | re.M),
    "service": re.compile(r"^Service:\s*(.+)$", re.I | re.M),
}
_MY_NAME = re.compile(r"\bmy name is\s+([A-Z][a-z]+(?:\s+[A-Z][a-z.'-]+){0,3})")
_FROM = re.compile(r"^From:\s*(.+)$", re.I | re.M)
_CITY = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}),\s*MI\b")

OFFICE_PHONE = "(616) 555-0148"
SHOP = "Lakeshore Comfort HVAC"


@dataclass
class Classification:
    category: str
    confidence: float
    urgency: str
    reasoning: str


@dataclass
class Extraction:
    fields: dict
    reasoning: str


def _matches(phrase: str, text: str) -> bool:
    if " " in phrase:
        return phrase in text
    return re.search(rf"\b{re.escape(phrase)}\b", text) is not None


def classify(subject: str, body: str, source: str = "email") -> Classification:
    text = f"{subject}\n{body}".lower()
    scores = {category: 0 for category in CATEGORIES}
    hit: list[str] = []
    for phrase, category, weight in _SIGNALS:
        if _matches(phrase, text):
            scores[category] += weight
            hit.append(phrase)
    if source == "invoice":
        scores["invoice"] += 5
        hit.append("source is an invoice")
    if any(token in text for token in ("estimated arrival", "arrival window", "are you coming")):
        scores["new_lead"] = max(0, scores["new_lead"] - 4)
        scores["scheduling"] += 2
    if any(token in text for token in ("no heat", "no cooling", "smell gas", "gas smell", "carbon monoxide")):
        scores["support"] += 2

    top = max(scores.values())
    if top <= 0:
        category = "support" if "?" in text else "new_lead"
        confidence = 0.41
        reasoning = "No strong keywords. Defaulted from the shape of the message."
    else:
        # Stable tie-break follows CATEGORIES order only after the true max.
        category = max(CATEGORIES, key=lambda name: (scores[name], -CATEGORIES.index(name)))
        ranked = sorted(scores.values(), reverse=True)
        margin = ranked[0] - ranked[1]
        confidence = min(0.97, 0.64 + min(margin, 8) * 0.035 + min(top, 10) * 0.008)
        shown = ", ".join(hit[:7]) if hit else "weighted keywords"
        reasoning = (
            f"Classified as {CATEGORY_LABELS[category]} "
            f"(score {scores[category]} vs next {ranked[1]}). Signals: {shown}."
        )
    urgency = _urgency(text, category)
    return Classification(category, round(confidence, 2), urgency, reasoning)


def _urgency(text: str, category: str) -> str:
    if any(token in text for token in ("smell gas", "gas smell", "carbon monoxide", "no heat", "no cooling", "no cool")):
        return "critical"
    if category == "spam":
        return "low"
    if category == "invoice" and "past due" in text:
        return "high"
    if category in {"support", "scheduling"} and any(
        token in text
        for token in ("asap", "as soon as possible", "burning smell", "water leak", "leaking", "today", "right now", "emergency")
    ):
        return "high"
    if category == "support" and any(
        token in text for token in ("no rush", "not urgent", "do not need a visit", "whenever you can")
    ):
        return "low"
    if category == "spam":
        return "low"
    if category in {"new_lead", "support", "scheduling", "invoice"}:
        return "medium"
    return "low"


def extract_fields(
    subject: str,
    body: str,
    sender_name: str | None = None,
    sender_email: str | None = None,
) -> Extraction:
    text = body or ""
    fields = {
        "name": _clean(_first(_LINE["name"], text) or _my_name(text) or _from_name(text) or sender_name),
        "email": _clean(_first_email(text) or sender_email),
        "phone": _normalize_phone(_first_phone(text)),
        "company": _clean(_first(_LINE["company"], text)),
        "amount": _amount(text),
        "due_date": _clean(_first_group(_DUE_RE, text)),
        "requested_service": _service(text),
        "location": _clean(_first(_LINE["address"], text) or _city(text)),
    }
    if fields["company"] and fields["name"] and fields["company"].lower() == fields["name"].lower():
        fields["name"] = _clean(sender_name) if sender_name and sender_name.lower() != fields["company"].lower() else None
    found = [label for label, value in (
        ("name", fields["name"]),
        ("email", fields["email"]),
        ("phone", fields["phone"]),
        ("company", fields["company"]),
        ("amount", fields["amount"]),
        ("due date", fields["due_date"]),
        ("service", fields["requested_service"]),
        ("location", fields["location"]),
    ) if value not in (None, "")]
    if found:
        reasoning = "Pulled " + ", ".join(found) + " with labeled lines and patterns. Empty fields were not guessed."
    else:
        reasoning = "No structured contact, money, or service fields were present."
    return Extraction(fields, reasoning)


def route(category: str) -> tuple[str, str]:
    queue = QUEUE_BY_CATEGORY.get(category, "Service desk")
    label = CATEGORY_LABELS.get(category, category)
    reasoning = (
        f"Business rule: {label} items always go to the {queue} queue. "
        "The queue map is fixed so a model cannot reroute money or emergencies."
    )
    return queue, reasoning


def draft(category: str, fields: dict, urgency: str, text: str) -> tuple[str, str, str]:
    """Return reply, next action, and reasoning."""
    name = _first_name(fields.get("name"))
    service = fields.get("requested_service") or "HVAC"
    contact = fields.get("phone") or fields.get("email") or "the contact on this message"
    location = fields.get("location")
    place = f" in {location}" if location else ""
    low = text.lower()

    if category == "spam":
        reply = (
            "No reply recommended.\n\n"
            "This looks like unsolicited sales outreach. Archive it. "
            "Do not open links or call the sender back."
        )
        action = "Archive. Do not reply."
        reasoning = "Quarantine policy: spam never gets a customer-facing draft."
        return reply, action, reasoning

    if category == "invoice" and any(token in low for token in ("amount due", "vendor:", "remit to", "past due")):
        money = _money(fields.get("amount"))
        due = fields.get("due_date") or "the due date on the document"
        who = fields.get("company") or fields.get("name") or "the sender"
        reply = (
            "Internal note — do not send this to a customer.\n\n"
            f"Bill from {who} for {money}, due {due}. "
            "Match it to an open job or to shop overhead, then schedule the payment."
        )
        action = f"Code the bill and schedule payment before {due}."
        reasoning = "Vendor bill detected, so the draft is an accounts-payable note instead of an email."
        return reply, action, reasoning

    if category == "invoice":
        money = _money(fields.get("amount"))
        reply = (
            f"Hi {name},\n\n"
            f"Thanks for writing {SHOP} about your account. "
            f"I'm checking the {money} balance and I'll confirm once it is reconciled.\n\n"
            f"— Maya Chen\n{SHOP}\nGrand Rapids, MI"
        )
        action = "Reconcile the payment, then send this confirmation."
        reasoning = "Customer billing question. Draft confirms we are checking it and does not promise a refund."
        return reply, action, reasoning

    if category == "support":
        when = "now" if urgency == "critical" else "today" if urgency == "high" else "shortly"
        reply = (
            f"Hi {name},\n\n"
            f"Thanks for contacting {SHOP}. We logged your {service.lower()} issue{place} "
            f"and a dispatcher will reach you at {contact} {when}.\n\n"
            f"If anything changes, call {OFFICE_PHONE}.\n\n"
            f"— Maya Chen\n{SHOP}\nGrand Rapids, MI"
        )
        reply = apply_safety_policy(reply, text)
        if urgency == "critical":
            action = "Call the customer now, then dispatch the on-call technician."
        elif urgency == "high":
            action = "Offer the next same-day window and assign a technician."
        else:
            action = "Send this reply and book a standard service window."
        reasoning = f"Support draft for a {urgency} {service.lower()} issue. Contact pulled from the message."
        if reply.startswith("If you smell gas"):
            reasoning += " Safety policy added a gas / CO preamble."
        return reply, action, reasoning

    if category == "scheduling":
        reply = (
            f"Hi {name},\n\n"
            f"We can take care of the {service.lower()} visit{place}. "
            f"Reply with a time that works, or call {OFFICE_PHONE} and we will lock the window.\n\n"
            f"— Scheduling\n{SHOP}\nGrand Rapids, MI"
        )
        action = "Confirm the window on the dispatch board, then send this reply."
        reasoning = "Scheduling draft asks the customer to confirm a window. It does not invent a technician name."
        return reply, action, reasoning

    reply = (
        f"Hi {name},\n\n"
        f"Thanks for thinking of {SHOP}. We received your request about {service.lower()}{place}. "
        f"A comfort advisor will call {contact} within one business day to confirm the scope "
        f"and set a site visit.\n\n"
        f"For a faster answer, call {OFFICE_PHONE}.\n\n"
        f"— Maya Chen\n{SHOP}\nGrand Rapids, MI"
    )
    action = "Call within one business day and log the opportunity on the sales queue."
    reasoning = "New-lead draft promises a call, not a price. Pricing stays with the advisor."
    return reply, action, reasoning


def apply_safety_policy(reply: str, text: str) -> str:
    low = text.lower()
    risky = ("smell gas" in low) or ("gas smell" in low) or ("carbon monoxide" in low)
    if not risky:
        return reply
    preamble = (
        "If you smell gas or suspect carbon monoxide, leave the building now "
        "and call your gas utility or 911 before anyone comes out.\n\n"
    )
    if preamble.strip() in reply:
        return reply
    return preamble + reply


def ingest_note(*, source: str, pdf_name: str | None, used_pdf: bool, character_count: int) -> tuple[str, str]:
    if used_pdf:
        decision = f"Read PDF {pdf_name}"
        reasoning = f"Extracted {character_count} characters from {pdf_name} before classification."
        return decision, reasoning
    if source == "web_form":
        return "Read web form", "Web form fields are already plain text. No attachment to read."
    if source == "invoice":
        return "Read invoice text", "Invoice arrived as text. No PDF was attached."
    return "Read email", "Email body is plain text. No attachment to read."


def _first(pattern: re.Pattern[str], text: str) -> str | None:
    match = pattern.search(text)
    if not match:
        return None
    return match.group(1).strip()


def _first_group(pattern: re.Pattern[str], text: str) -> str | None:
    match = pattern.search(text)
    return match.group(1).strip() if match else None


def _my_name(text: str) -> str | None:
    match = _MY_NAME.search(text)
    return match.group(1).strip() if match else None


def _from_name(text: str) -> str | None:
    match = _FROM.search(text)
    if not match:
        return None
    raw = match.group(1)
    raw = raw.split("<", 1)[0].strip().strip('"')
    if "@" in raw or not raw:
        return None
    return raw


def _first_email(text: str) -> str | None:
    match = _EMAIL_RE.search(text)
    return match.group(0) if match else None


def _first_phone(text: str) -> str | None:
    match = _PHONE_RE.search(text)
    return match.group(0) if match else None


def _normalize_phone(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return raw.strip()
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"


def _amount(text: str) -> float | None:
    labeled = _LABELED_AMOUNT.search(text)
    if labeled:
        return float(labeled.group(1).replace(",", ""))
    amounts = []
    for match in _MONEY_RE.finditer(text):
        number = match.group(1).replace(",", "")
        cents = match.group(2) or "00"
        amounts.append(float(f"{number}.{cents}"))
    if not amounts:
        return None
    return amounts[-1]


def _service(text: str) -> str | None:
    labeled = _first(_LINE["service"], text)
    if labeled:
        return labeled.strip()
    low = text.lower()
    for phrase, label in _SERVICES:
        if phrase == "rtu":
            if re.search(r"\brtu\b", low):
                return label
            continue
        if phrase in low:
            return label
    return None


def _city(text: str) -> str | None:
    match = _CITY.search(text)
    if not match:
        return None
    return f"{match.group(1)}, MI"


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.replace("\n", " ").split()).strip(" -")
    return cleaned or None


def _first_name(full: str | None) -> str:
    if not full:
        return "there"
    return full.split()[0]


def _money(amount: float | None) -> str:
    if amount is None:
        return "the amount shown"
    return f"${amount:,.2f}"
