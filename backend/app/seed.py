"""Seed a believable two-week inbox for Lakeshore Comfort HVAC.

Most items are already classified so the dashboard is alive when the app
opens. Eight stay pending so a prospect can watch the agent run.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AuditEvent, Item, utcnow
from app.pdfutil import make_single_page_pdf
from app.services import ensure_settings, process_item, review_item

# Each spec's expect_* fields are for tests. They are not stored.
SEED_SPECS: list[dict] = [
    {
        "ref": "LC-3101",
        "source": "email",
        "subject": "New construction — six furnaces in Caledonia",
        "sender_name": "Kelly Brooks",
        "sender_email": "kelly.brooks@brooksbilt.example",
        "hours_ago": 86,
        "process": True,
        "resolution": "approve",
        "note": "Looks good. I'll call Kelly this afternoon.",
        "expect_category": "new_lead",
        "expect_urgency": "medium",
        "body": """From: Kelly Brooks <kelly.brooks@brooksbilt.example>

Hello Lakeshore,

Brooks Built Homes is starting new construction on six houses in Caledonia, MI this spring. We need a bid for furnace and air conditioner rough-in, startup, and first-season warranty on each home.

Company: Brooks Built Homes
My name is Kelly Brooks.
Phone: (616) 555-0104

Kelly Brooks
Project manager
""",
    },
    {
        "ref": "LC-3102",
        "source": "email",
        "subject": "Checking you received our quote request",
        "sender_name": "Evan Moore",
        "sender_email": "evan.moore@example.com",
        "hours_ago": 78,
        "process": True,
        "resolution": "reject",
        "note": "Already booked for Tuesday. No second reply.",
        "expect_category": "new_lead",
        "expect_urgency": "medium",
        "body": """From: Evan Moore <evan.moore@example.com>

Hi — just checking you got our quote request from last week for a boiler replacement at the rental house in Lowell, MI.

My name is Evan Moore.
Phone: (616) 555-0119

Thanks,
Evan Moore
""",
    },
    {
        "ref": "LC-3103",
        "source": "email",
        "subject": "Quote for a ductless mini-split in the sunroom",
        "sender_name": "Gina Alvarez",
        "sender_email": "gina.alvarez@example.com",
        "hours_ago": 70,
        "process": True,
        "expect_category": "new_lead",
        "expect_urgency": "medium",
        "body": """From: Gina Alvarez <gina.alvarez@example.com>

Hi, we are looking for a quote on a ductless mini-split for a sunroom in Wyoming, MI. How much for a single zone, and do you handle the electrical?

My name is Gina Alvarez.
Phone: (616) 555-0149
Address: 441 36th St SW, Wyoming, MI
""",
    },
    {
        "ref": "LC-3104",
        "source": "email",
        "subject": "Fellowship hall air conditioner",
        "sender_name": "Lynn Abebe",
        "sender_email": "lynn.abebe@gracehill.example",
        "hours_ago": 64,
        "process": True,
        "expect_category": "new_lead",
        "expect_urgency": "medium",
        "body": """From: Lynn Abebe <lynn.abebe@gracehill.example>

Good morning,

Grace Hill Church would like an estimate for air conditioner replacement in the fellowship hall. The building is in Grand Rapids, MI. We can meet on a weekday morning.

My name is Lynn Abebe.
Phone: (616) 555-0166
Company: Grace Hill Church
""",
    },
    {
        "ref": "LC-3105",
        "source": "email",
        "subject": "Boiler replacement for a 4-unit on Wealthy",
        "sender_name": "Marcus Hale",
        "sender_email": "marcus.hale@wealthystreet.example",
        "hours_ago": 58,
        "process": True,
        "expect_category": "new_lead",
        "expect_urgency": "medium",
        "body": """From: Marcus Hale <marcus.hale@wealthystreet.example>

I own a 4-unit on Wealthy St and need a quote for boiler replacement before February. Tenants still have heat, so this is planned work.

Company: Wealthy Street Rentals
My name is Marcus Hale.
Phone: (616) 555-0181
Address: 640 Wealthy St SE, Grand Rapids, MI
""",
    },
    {
        "ref": "LC-3106",
        "source": "email",
        "subject": "Heat pump quote for a Rockford rental",
        "sender_name": "Danielle Frost",
        "sender_email": "danielle.frost@frostproperty.example",
        "hours_ago": 52,
        "process": True,
        "expect_category": "new_lead",
        "expect_urgency": "medium",
        "body": """From: Danielle Frost <danielle.frost@frostproperty.example>

Hello, we'd like a heat pump quote for a rental in Rockford, MI. The current furnace is fine for now; this is a replacement we want priced.

Company: Frost Property Group
My name is Danielle Frost.
Phone: (616) 555-0190
""",
    },
    {
        "ref": "LC-3107",
        "source": "email",
        "subject": "Burning smell when the furnace starts",
        "sender_name": "Patrick Nguyen",
        "sender_email": "patrick.nguyen@example.com",
        "hours_ago": 47,
        "process": True,
        "expect_category": "support",
        "expect_urgency": "high",
        "body": """From: Patrick Nguyen <patrick.nguyen@example.com>

There is a burning smell when the furnace starts at our house in Hudsonville, MI. Please treat this as urgent. Heat is still running.

My name is Patrick Nguyen.
Phone: (616) 555-0191
""",
    },
    {
        "ref": "LC-3108",
        "source": "email",
        "subject": "What is included in the maintenance plan?",
        "sender_name": "Robin Ellis",
        "sender_email": "robin.ellis@example.com",
        "hours_ago": 44,
        "process": True,
        "expect_category": "support",
        "expect_urgency": "low",
        "body": """From: Robin Ellis <robin.ellis@example.com>

What is included in the maintenance plan we signed in April? Do not need a visit yet — we just want to know if filters are covered.

My name is Robin Ellis.
East Grand Rapids, MI
""",
    },
    {
        "ref": "LC-3109",
        "source": "email",
        "subject": "Upstairs is cold, downstairs is fine",
        "sender_name": "Jill Santos",
        "sender_email": "jill.santos@example.com",
        "hours_ago": 40,
        "process": True,
        "expect_category": "support",
        "expect_urgency": "medium",
        "body": """From: Jill Santos <jill.santos@example.com>

The upstairs bedrooms are much colder than the first floor. It is an uneven temperature problem, not a full outage. Can someone look this week?

My name is Jill Santos.
Phone: (616) 555-0128
Address: 88 Kraft Ave, Caledonia, MI
""",
    },
    {
        "ref": "LC-3110",
        "source": "email",
        "subject": "Water leak at the air handler",
        "sender_name": "Omar Haddad",
        "sender_email": "omar.haddad@example.com",
        "hours_ago": 36,
        "process": True,
        "expect_category": "support",
        "expect_urgency": "high",
        "body": """From: Omar Haddad <omar.haddad@example.com>

Water leak at the air handler in the basement. It started this morning and I have towels down. Please come today.

My name is Omar Haddad.
Phone: (616) 555-0139
Address: 1901 Byron Center Ave, Wyoming, MI
""",
    },
    {
        "ref": "LC-3111",
        "source": "email",
        "subject": "What filter size did you put in last spring?",
        "sender_name": "Beth Yoder",
        "sender_email": "beth.yoder@example.com",
        "hours_ago": 33,
        "process": True,
        "resolution": "approve",
        "note": "Sent the size from the job notes.",
        "expect_category": "support",
        "expect_urgency": "low",
        "body": """From: Beth Yoder <beth.yoder@example.com>

No rush — what filter size did you put in the Carrier last spring? I want to buy a spare.

My name is Beth Yoder.
Phone: (616) 555-0108
Grand Rapids, MI
""",
    },
    {
        "ref": "LC-3112",
        "source": "email",
        "subject": "Squeal from the furnace on startup",
        "sender_name": "Tom Becker",
        "sender_email": "tom.becker@example.com",
        "hours_ago": 30,
        "process": True,
        "expect_category": "support",
        "expect_urgency": "medium",
        "body": """From: Tom Becker <tom.becker@example.com>

Strange noise — a squeal — from the furnace for about a minute after it starts. Heat is working. It began last week.

My name is Tom Becker.
Phone: (616) 555-0177
Rockford, MI
""",
    },
    {
        "ref": "LC-3113",
        "source": "invoice",
        "subject": "Invoice MS-2204 from Mitten Sheet Metal",
        "sender_name": "Mitten Sheet Metal",
        "sender_email": "ar@mittensheetmetal.example",
        "hours_ago": 28,
        "process": True,
        "pdf_name": "MS-2204.pdf",
        "expect_category": "invoice",
        "expect_urgency": "medium",
        "expect_amount": 860.00,
        "pdf_lines": [
            "Vendor: Mitten Sheet Metal",
            "Invoice: MS-2204",
            "Bill to: Lakeshore Comfort HVAC",
            "1842 Division Ave S",
            "Date: November 28, 2026",
            "Due date: December 28, 2026",
            "Terms: Net 30",
            "",
            "Description: Custom return-air plenums (2)",
            "Amount due: $860.00",
            "",
            "Remit to: ar@mittensheetmetal.example",
        ],
    },
    {
        "ref": "LC-3114",
        "source": "invoice",
        "subject": "Statement WC-10933 from Wolverine Comfort Wholesale",
        "sender_name": "Wolverine Comfort Wholesale",
        "sender_email": "billing@wolverinecomfort.example",
        "hours_ago": 26,
        "process": True,
        "pdf_name": "WC-10933.pdf",
        "expect_category": "invoice",
        "expect_urgency": "medium",
        "expect_amount": 2410.55,
        "pdf_lines": [
            "Vendor: Wolverine Comfort Wholesale",
            "Invoice: WC-10933",
            "This is a statement of account.",
            "Bill to: Lakeshore Comfort HVAC",
            "Date: December 1, 2026",
            "Due date: December 15, 2026",
            "Terms: Net 30",
            "",
            "Condenser fan motors, capacitors, contactor",
            "Amount due: $2,410.55",
            "",
            "Remit to: billing@wolverinecomfort.example",
        ],
    },
    {
        "ref": "LC-3115",
        "source": "email",
        "subject": "Duplicate charge on my card",
        "sender_name": "Naomi Reed",
        "sender_email": "naomi.reed@example.com",
        "hours_ago": 24,
        "process": True,
        "expect_category": "invoice",
        "expect_urgency": "medium",
        "expect_amount": 189.00,
        "body": """From: Naomi Reed <naomi.reed@example.com>

Hi, I think there is a duplicate charge. You charged my card twice for the November tune-up, $189.00 each. Can you check?

My name is Naomi Reed.
Phone: (616) 555-0155
Grand Rapids, MI
""",
    },
    {
        "ref": "LC-3116",
        "source": "email",
        "subject": "Past due notice — invoice GR-87900",
        "sender_name": "Grand River Supply Co.",
        "sender_email": "accounts@grandriversupply.example",
        "hours_ago": 22,
        "process": True,
        "expect_category": "invoice",
        "expect_urgency": "high",
        "expect_amount": 640.12,
        "body": """From: Grand River Supply Accounts <accounts@grandriversupply.example>

Vendor: Grand River Supply Co.
Past due notice for Lakeshore Comfort HVAC.

Invoice GR-87900
Amount due: $640.12
Due date: November 30, 2026
Please remit to accounts@grandriversupply.example
""",
    },
    {
        "ref": "LC-3117",
        "source": "email",
        "subject": "Confirm tomorrow's maintenance visit",
        "sender_name": "Peter Lang",
        "sender_email": "peter.lang@example.com",
        "hours_ago": 20,
        "process": True,
        "resolution": "approve",
        "note": "Board already shows 8–10. Sent the confirmation.",
        "expect_category": "scheduling",
        "expect_urgency": "medium",
        "body": """From: Peter Lang <peter.lang@example.com>

Please confirm tomorrow's maintenance visit between 8 and 10. I'll be working from home.

My name is Peter Lang.
Phone: (616) 555-0122
Address: 15 Elm St, Grandville, MI
""",
    },
    {
        "ref": "LC-3118",
        "source": "web_form",
        "subject": "Website request — first maintenance visit",
        "sender_name": "Hannah Cole",
        "sender_email": "hannah.cole@example.com",
        "hours_ago": 18,
        "process": True,
        "expect_category": "scheduling",
        "expect_urgency": "medium",
        "body": """Web form submitted on lakeshorecomfort.example

Name: Hannah Cole
Email: hannah.cole@example.com
Phone: (616) 555-0141
Address: 510 N Hudson, Lowell, MI
Service: Maintenance visit

Message: We bought the house last month and want to schedule our first maintenance visit. Weekday mornings are best.
""",
    },
    {
        "ref": "LC-3119",
        "source": "email",
        "subject": "Please move the furnace install off Tuesday",
        "sender_name": "Luis Ortega",
        "sender_email": "luis.ortega@example.com",
        "hours_ago": 16,
        "process": True,
        "expect_category": "scheduling",
        "expect_urgency": "medium",
        "body": """From: Luis Ortega <luis.ortega@example.com>

Please move the install date for the furnace we already purchased. Tuesday conflicts with work. Friday is open.

My name is Luis Ortega.
Phone: (616) 555-0184
Kentwood, MI
""",
    },
    {
        "ref": "LC-3120",
        "source": "email",
        "subject": "Are you still coming between 1 and 3?",
        "sender_name": "Grace Miller",
        "sender_email": "grace.miller@example.com",
        "hours_ago": 14,
        "process": True,
        "expect_category": "scheduling",
        "expect_urgency": "high",
        "body": """From: Grace Miller <grace.miller@example.com>

Are you coming between 1 and 3 today for the tune-up? I need to leave for school pickup at 3:15.

My name is Grace Miller.
Phone: (616) 555-0114
Hudsonville, MI
""",
    },
    {
        "ref": "LC-3121",
        "source": "email",
        "subject": "Can we move the visit to the morning?",
        "sender_name": "Irene Cho",
        "sender_email": "irene.cho@caledoniadental.example",
        "hours_ago": 13,
        "process": True,
        "expect_category": "scheduling",
        "expect_urgency": "medium",
        "body": """From: Irene Cho <irene.cho@caledoniadental.example>

Our office closes early on Wednesday. Can we schedule a maintenance visit in the morning instead of 3 pm?

Company: Caledonia Dental
My name is Irene Cho.
Phone: (616) 555-0170
Caledonia, MI
""",
    },
    {
        "ref": "LC-3122",
        "source": "email",
        "subject": "Merchant services for HVAC shops",
        "sender_name": "Northshore Payments",
        "sender_email": "hello@northshorepay.example",
        "hours_ago": 12,
        "process": True,
        "resolution": "approve",
        "note": "Confirmed junk.",
        "expect_category": "spam",
        "expect_urgency": "low",
        "body": """From: Northshore Payments <hello@northshorepay.example>

Lower your card fees with our merchant services program built for contractors. Book a 15-minute call this week. This mailbox is not a customer of yours.
""",
    },
    {
        "ref": "LC-3123",
        "source": "email",
        "subject": "Exclusive HVAC leads in Kent County",
        "sender_name": "LeadWell",
        "sender_email": "offers@leadwell.example",
        "hours_ago": 11,
        "process": True,
        "expect_category": "spam",
        "expect_urgency": "low",
        "body": """From: LeadWell <offers@leadwell.example>

Buy HVAC leads in Kent County. Fresh exclusive HVAC leads delivered every morning. Homeowners are waiting. Unsubscribe at the link in our footer.
""",
    },
    {
        "ref": "LC-3124",
        "source": "email",
        "subject": "No heat in Ada — house is 58 and dropping",
        "sender_name": "Derek Holcomb",
        "sender_email": "derek.holcomb@example.com",
        "hours_ago": 1,
        "highlight": True,
        "process": False,
        "expect_category": "support",
        "expect_urgency": "critical",
        "body": """From: Derek Holcomb <derek.holcomb@example.com>

Hi Lakeshore team,

We have no heat at our house in Ada, MI. The furnace was short cycling this morning and now it is dead. The house is 58 degrees and dropping, and the kids are home.

My name is Derek Holcomb.
Phone: (616) 555-0172
Address: 814 Dogwood Ave, Ada, MI

Please send someone today.

Derek Holcomb
""",
    },
    {
        "ref": "LC-3125",
        "source": "web_form",
        "subject": "Website request — furnace replacement",
        "sender_name": "Priya Shah",
        "sender_email": "priya.shah@example.com",
        "hours_ago": 2,
        "process": False,
        "expect_category": "new_lead",
        "expect_urgency": "medium",
        "body": """Web form submitted on lakeshorecomfort.example

Name: Priya Shah
Email: priya.shah@example.com
Phone: (616) 555-0133
Company: Shah Household
Address: 27 Plymouth Rd SE, East Grand Rapids, MI
Service: Furnace replacement

Message: Our furnace is 22 years old. We would like a quote for a new furnace before January. Two-story colonial, about 2,400 sq ft.
""",
    },
    {
        "ref": "LC-3126",
        "source": "invoice",
        "subject": "Invoice GR-88421 from Grand River Supply",
        "sender_name": "Grand River Supply Co.",
        "sender_email": "accounts@grandriversupply.example",
        "hours_ago": 3,
        "process": False,
        "pdf_name": "GR-88421.pdf",
        "expect_category": "invoice",
        "expect_urgency": "medium",
        "expect_amount": 1142.68,
        "pdf_lines": [
            "Vendor: Grand River Supply Co.",
            "Invoice: GR-88421",
            "Bill to: Lakeshore Comfort HVAC",
            "1842 Division Ave S",
            "Date: November 20, 2026",
            "Due date: December 20, 2026",
            "Terms: Net 30",
            "",
            "4  Run capacitor 45/5          186.00",
            "6  Contactor 2-pole 40A        252.00",
            "2  Blower motor 1/2 HP         640.00",
            "Tax                              64.68",
            "Amount due: $1,142.68",
            "",
            "Remit to: accounts@grandriversupply.example",
        ],
    },
    {
        "ref": "LC-3127",
        "source": "email",
        "subject": "Need to reschedule Thursday's tune-up",
        "sender_name": "Helen Park",
        "sender_email": "helen.park@example.com",
        "hours_ago": 4,
        "process": False,
        "expect_category": "scheduling",
        "expect_urgency": "medium",
        "body": """From: Helen Park <helen.park@example.com>

Hello, please reschedule my tune-up. Thursday no longer works. I can do Friday morning at the house in Holland, MI.

My name is Helen Park.
Phone: (616) 555-0164
""",
    },
    {
        "ref": "LC-3128",
        "source": "email",
        "subject": "SEO services for your HVAC website",
        "sender_name": "Growth Pilot",
        "sender_email": "noreply@growthpilot.example",
        "hours_ago": 5,
        "process": False,
        "expect_category": "spam",
        "expect_urgency": "low",
        "body": """From: Growth Pilot <noreply@growthpilot.example>

We offer SEO services and a web design package that will increase your ranking on Google. Exclusive backlink opportunities for contractors this month.

Unsubscribe: https://growthpilot.example/unsub
""",
    },
    {
        "ref": "LC-3129",
        "source": "email",
        "subject": "Quote for two rooftop units — Muskegon plant",
        "sender_name": "Andre Williams",
        "sender_email": "andre.williams@northwindplastics.example",
        "hours_ago": 6,
        "process": False,
        "expect_category": "new_lead",
        "expect_urgency": "medium",
        "body": """From: Andre Williams <andre.williams@northwindplastics.example>

Hello,

Please request a quote for rooftop unit replacement at our Muskegon, MI plant. Two RTUs from 2006, about 40,000 sq ft. We want pricing this month, not an emergency dispatch.

Company: Northwind Plastics
My name is Andre Williams.
Phone: (231) 555-0144
""",
    },
    {
        "ref": "LC-3130",
        "source": "email",
        "subject": "Thermostat is blank after the outage",
        "sender_name": "Chris Adelman",
        "sender_email": "chris.adelman@example.com",
        "hours_ago": 7,
        "process": False,
        "expect_category": "support",
        "expect_urgency": "medium",
        "body": """From: Chris Adelman <chris.adelman@example.com>

Hi, the thermostat is blank at our Kentwood, MI house after last night's outage. The furnace seems fine when I cycle the breaker, but the thermostat never lights up. This should be under warranty from the work you did in March.

My name is Chris Adelman.
Phone: (616) 555-0188
""",
    },
    {
        "ref": "LC-3131",
        "source": "email",
        "subject": "Heat pump blowing cold air",
        "sender_name": "Alicia Grant",
        "sender_email": "alicia.grant@example.com",
        "hours_ago": 34,
        "process": True,
        "expect_category": "support",
        "expect_urgency": "high",
        "body": """From: Alicia Grant <alicia.grant@example.com>

Our heat pump is blowing cold air and the house will not stay warm. Can you come as soon as possible?

My name is Alicia Grant.
Phone: (616) 555-0102
Holland, MI
""",
    },
    {
        "ref": "LC-3132",
        "source": "email",
        "subject": "Did my payment post for invoice 4419?",
        "sender_name": "Sandra Okonkwo",
        "sender_email": "sandra.okonkwo@example.com",
        "hours_ago": 8,
        "process": False,
        "expect_category": "invoice",
        "expect_urgency": "medium",
        "expect_amount": 486.20,
        "body": """From: Sandra Okonkwo <sandra.okonkwo@example.com>

Hi Maya, did my payment post for invoice 4419? I paid $486.20 by card on Monday and the portal still shows a balance due.

My name is Sandra Okonkwo.
Phone: (616) 555-0120
Address: 90 Fuller Ave SE, Grand Rapids, MI
""",
    },
    {
        "ref": "LC-3133",
        "source": "email",
        "subject": "Business loan approval waiting",
        "sender_name": "Harbor Capital Desk",
        "sender_email": "notices@harborcapital.example",
        "hours_ago": 9,
        "process": True,
        "expect_category": "spam",
        "expect_urgency": "low",
        "body": """From: Harbor Capital Desk <notices@harborcapital.example>

Your business loan has been pre-selected. Funds in 24 hours. Cryptocurrency collateral accepted. This is not a reply to a customer job.

Unsubscribe: https://harborcapital.example/optout
""",
    },
]


def pdf_directory() -> Path:
    return Path(get_settings().resolved_database_path).parent / "pdfs"


def ensure_seed(session: Session) -> None:
    ensure_settings(session)
    count = session.scalar(select(func.count()).select_from(Item)) or 0
    if count:
        return
    _load_specs(session)


def reset_demo(session: Session) -> None:
    session.query(AuditEvent).delete()
    session.query(Item).delete()
    session.flush()
    folder = pdf_directory()
    if folder.exists():
        for path in folder.glob("*.pdf"):
            path.unlink()
    ensure_settings(session)
    _load_specs(session)


def _load_specs(session: Session) -> None:
    now = utcnow()
    folder = pdf_directory()
    folder.mkdir(parents=True, exist_ok=True)
    for spec in SEED_SPECS:
        pdf_path = None
        body = spec.get("body") or ""
        if spec.get("pdf_lines"):
            pdf_path = folder / spec["pdf_name"]
            pdf_path.write_bytes(make_single_page_pdf(spec["pdf_lines"]))
            body = body or "\n".join(spec["pdf_lines"])
        item = Item(
            external_ref=spec["ref"],
            source=spec["source"],
            subject=spec["subject"],
            body=body,
            pdf_name=spec.get("pdf_name"),
            pdf_path=str(pdf_path) if pdf_path else None,
            sender_name=spec.get("sender_name"),
            sender_email=spec.get("sender_email"),
            received_at=now - timedelta(hours=spec["hours_ago"]),
            status="pending",
            highlight=bool(spec.get("highlight")),
        )
        session.add(item)
        session.flush()
        if spec.get("process"):
            process_item(session, item.id)
            if spec.get("resolution"):
                review_item(
                    session,
                    item.id,
                    action=spec["resolution"],
                    reply=item.suggested_reply,
                    note=spec.get("note"),
                )
