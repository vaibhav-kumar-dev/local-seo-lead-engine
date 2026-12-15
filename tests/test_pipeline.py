import json
from pathlib import Path

import pytest

from app.pipeline.audit import audit, summary
from app.pipeline.draft import TemplateWriter, is_grounded, write_draft
from app.pipeline.guard import can_draft, can_send
from app.pipeline.runner import run_pipeline
from app.retry import RunLog, TransientError, with_retry
from app.store import Store

DATA = json.loads((Path(__file__).resolve().parents[1] / "data" / "sample_places.json").read_text())
BY_NAME = {p["name"]: p for p in DATA}


def test_weights_add_up_to_100():
    findings = audit(BY_NAME["Northpaw HVAC"])
    assert sum(f.weight for f in findings) == 100


def test_audit_quotes_real_values():
    findings = {f.key: f for f in audit(BY_NAME["Kettle Creek Plumbing"])}
    assert not findings["gbp_reviews"].passed
    assert "23 reviews" in findings["gbp_reviews"].evidence


def test_score_is_health_complement():
    s = summary(audit(BY_NAME["Copperline Electric"]))
    assert s["health"] + s["opportunity"] == 100


@pytest.mark.parametrize("name,reason", [
    ("Fernbrook Landscapes", "risky"),
    ("Lantern Electric Services", "invalid"),
    ("Pinehollow Lawn & Garden", "opt-out"),
])
def test_guard_blocks_unsafe_outreach(name, reason):
    verdict = can_draft(BY_NAME[name], opt_outs=set(), contacted_domains=set())
    assert not verdict.ok and reason in verdict.reason


def test_nothing_sends_without_approval():
    verdict = can_send({"status": "pending"}, sent_today=0, daily_cap=40, local_hour=10)
    assert not verdict.ok


def test_send_respects_cap_and_hours():
    assert not can_send({"status": "approved"}, sent_today=40, daily_cap=40, local_hour=10).ok
    assert not can_send({"status": "approved"}, sent_today=0, daily_cap=40, local_hour=21).ok
    assert can_send({"status": "approved"}, sent_today=3, daily_cap=40, local_hour=10).ok


def test_ai_draft_with_made_up_numbers_is_rejected():
    place = BY_NAME["Kettle Creek Plumbing"]
    findings = audit(place)

    class LyingWriter:
        name = "fake"

        def write(self, place, findings):
            return {"subject": "x", "body": "You lost 87 calls last month.", "writer": "fake", "evidence_keys": []}

    draft = write_draft(place, findings, writer=LyingWriter())
    assert draft["writer"] == "template"
    assert "note" in draft


def test_template_draft_is_grounded():
    place = BY_NAME["Ridgeback Roofing Co."]
    findings = audit(place)
    draft = TemplateWriter().write(place, findings)
    assert is_grounded(draft["body"], findings, place)


def test_retry_then_success():
    log, calls = RunLog(), {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 2:
            raise TransientError("timeout")
        return "ok"

    assert with_retry(flaky, log=log, step="audit", sleep=lambda s: None) == "ok"
    assert log.events[0]["level"] == "retry"


def test_pipeline_drops_duplicates_and_chains():
    run = run_pipeline(Store(), DATA, flaky={"p05"})
    assert run["counts"]["found"] == 20
    assert run["counts"]["kept"] == 18
    assert any(e["level"] == "retry" for e in run["events"])
