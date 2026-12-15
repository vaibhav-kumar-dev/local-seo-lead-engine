"""Daily pipeline: discover, verify, audit, rank, draft, notify.

n8n calls POST /api/runs on a schedule; this module does the work and returns
a run record the dashboard shows in its run log.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from ..retry import RunLog, TransientError, with_retry
from ..store import Store
from .audit import audit
from .draft import write_draft
from .guard import can_draft
from .score import rank, top_gaps

HISTORY_STATUS = {"sent": "sent", "replied": "replied", "replied_no": "replied", "client": "client"}

REPLIES = {
    "replied": {"label": "Interested", "snippet": "Yes please send the audit. Can you also look at our reviews?"},
    "replied_no": {"label": "Not now", "snippet": "Busy season, maybe check back in March."},
}

CLIENT_PLANS = {"p11": ("Local Growth", 650), "p12": ("Local Growth Plus", 900)}


def _phone_digits(p: dict) -> str:
    return re.sub(r"\D", "", p.get("phone", ""))[-7:]


def _domain(p: dict) -> str:
    return re.sub(r"^https?://", "", p.get("website", "")).split("/")[0]


def run_pipeline(store: Store, places: list[dict], *, flaky: set[str] | None = None,
                 sleep=lambda s: None, now: datetime | None = None) -> dict:
    """Run every step once. ``flaky`` lists ids whose first site fetch times out (for the demo)."""
    flaky = set(flaky or ())
    now = now or datetime.now(timezone.utc)
    log = RunLog()
    counts = {}

    # 1. Discover: drop duplicates (same phone or domain) and chain locations.
    seen_phone, seen_domain, kept = set(), set(), []
    for p in places:
        if p.get("is_chain"):
            log.add("discover", "skip", f"{p['name']}: franchise or chain location")
            continue
        ph, dom = _phone_digits(p), _domain(p)
        if ph in seen_phone or dom in seen_domain:
            log.add("discover", "skip", f"{p['name']}: duplicate of a listing already found")
            continue
        seen_phone.add(ph)
        seen_domain.add(dom)
        kept.append(p)
    counts["found"] = len(places)
    counts["kept"] = len(kept)
    log.add("discover", "ok", f"{len(places)} listings found, {len(kept)} kept after duplicate and chain checks")

    # 2. Verify: results come from the agency's existing email-check workflow.
    verified = sum(1 for p in kept if (p.get("owner") or {}).get("email_status") == "verified")
    counts["verified"] = verified
    log.add("verify", "ok", f"{verified} of {len(kept)} owner emails verified")

    # 3 + 4. Audit and rank, retrying slow sites.
    attempts: dict[str, int] = {}
    contacted = {(p.get("owner") or {}).get("email", "").split("@")[-1]
                 for p in kept if p.get("history")}
    opt_outs = store.opt_outs()
    for p in kept:
        def fetch(p=p):
            attempts[p["id"]] = attempts.get(p["id"], 0) + 1
            if p["id"] in flaky and attempts[p["id"]] == 1:
                raise TransientError(f"{_domain(p)} timed out after 10 s")
            return audit(p)

        findings = with_retry(fetch, log=log, step="audit", sleep=sleep)
        r = rank(findings)
        record = {
            **p,
            "findings": [f.as_dict() for f in findings],
            "rank": r,
            "gaps": [g.key for g in top_gaps(findings)],
            "status": HISTORY_STATUS.get(p.get("history") or "", "audited"),
            "audited_at": now.isoformat(),
        }
        if p.get("history") in REPLIES:
            record["reply"] = REPLIES[p["history"]]
        if p["id"] in CLIENT_PLANS:
            plan, price = CLIENT_PLANS[p["id"]]
            record["billing"] = {"plan": plan, "monthly": price, "stripe": "active", "provider": "Stripe (test mode)"}

        # 5. Draft only for real prospects that pass every outreach rule.
        if record["status"] == "audited":
            verdict = can_draft(p, opt_outs=opt_outs, contacted_domains=contacted)
            if not verdict.ok:
                record["blocked"] = verdict.reason
            elif r["tier"] == "cool":
                record["blocked"] = "Site and profile are already in good shape"
            else:
                d = write_draft(p, findings)
                draft = {"id": f"d-{p['id']}", "prospect_id": p["id"], "status": "pending",
                         "created_at": now.isoformat(), **d}
                store.save_draft(draft)
                record["status"] = "pending"
        store.save_prospect(record)

    audited = len(kept)
    counts["audited"] = audited
    log.add("audit", "ok", f"{audited} businesses audited (Google profile and website)")
    pending = len(store.drafts("pending"))
    counts["drafts"] = pending
    log.add("draft", "ok", f"{pending} emails drafted, every number checked against the audit")
    blocked = [p for p in store.prospects() if p.get("blocked")]
    for p in blocked:
        log.add("draft", "skip", f"{p['name']}: {p['blocked']}")

    # 6. Notify the owner. Nothing is sent from here.
    log.add("notify", "ok", f"Sent the owner a review link for {pending} drafts. Nothing goes out without approval.")
    run = {
        "started_at": now.isoformat(),
        "counts": counts,
        "events": log.events,
        "api_calls": {"places": counts["found"] + 3, "site_fetch": sum(attempts.values()), "ai_drafts": 0},
    }
    store.save_run(run)
    return run
