"""Human-approved delivery hook.

The demo never contacts a mailbox or accounting system. A client sprint
replaces `deliver_approved_reply` with Microsoft Graph, Gmail, or the
team's help desk, and leaves the call site behind the review action.
"""

from __future__ import annotations


def deliver_approved_reply(*, recipient: str | None, body: str, category: str | None) -> str:
    destination = recipient or "no recipient on file"
    text = body.strip()
    if category == "spam" or text.lower().startswith("no reply"):
        return (
            f"Archive approved. Nothing sent to {destination}. "
            "Simulated only — no external system was contacted."
        )
    if text.startswith("Internal note"):
        return (
            "Logged for accounts payable. No email was sent. "
            "Simulated only — no external system was contacted."
        )
    return (
        f"Logged as sent to {destination}. Simulated only — "
        "no email left this machine."
    )


def display_destination(*, recipient: str | None, body: str | None, category: str | None) -> str:
    """Label for the dashboard. Archive and internal notes must not look like emails we sent."""
    text = (body or "").strip()
    if category == "spam" or text.lower().startswith("no reply"):
        return "Archived · not sent"
    if text.startswith("Internal note"):
        return "Logged for accounts payable"
    return recipient or "no recipient on file"
