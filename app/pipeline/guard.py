"""Safety rules for outreach. Nothing is sent unless every rule passes."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Verdict:
    ok: bool
    reason: str


def can_draft(place: dict, *, opt_outs: set[str], contacted_domains: set[str]) -> Verdict:
    """May we even write to this business?"""
    owner = place.get("owner") or {}
    email = owner.get("email")
    if place.get("is_chain"):
        return Verdict(False, "Franchise or chain location")
    if not email:
        return Verdict(False, "No owner email found")
    status = owner.get("email_status")
    if status != "verified":
        return Verdict(False, f"Email check says {status or 'unchecked'}, not verified")
    domain = email.split("@", 1)[1]
    if place.get("opted_out") or email in opt_outs or domain in opt_outs:
        return Verdict(False, "On the opt-out list")
    if domain in contacted_domains:
        return Verdict(False, "Already contacted this business")
    return Verdict(True, "Ready for a draft")


def can_send(draft: dict, *, sent_today: int, daily_cap: int, local_hour: int) -> Verdict:
    """Hard gate in front of the mail sender."""
    if draft.get("status") != "approved":
        return Verdict(False, "Waiting for owner approval")
    if sent_today >= daily_cap:
        return Verdict(False, f"Daily cap of {daily_cap} emails reached")
    if not 8 <= local_hour < 18:
        return Verdict(False, "Outside 8am to 6pm in the prospect's time zone")
    return Verdict(True, "Clear to send")
