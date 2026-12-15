"""Writes the first outreach email for a prospect.

Two writers share one interface:
- TemplateWriter: no API key needed, fully predictable.
- ClaudeWriter: used only when ANTHROPIC_API_KEY is set. Its output must pass
  ``is_grounded`` (every number in the email must come from the audit
  evidence), otherwise the pipeline falls back to the template.
"""
from __future__ import annotations

import os
import re
from typing import Protocol

from .audit import Finding
from .score import top_gaps

SENDER = {"name": "Sam Rivera", "agency": "Streetlevel Local (demo agency)"}
TRADE_NOUN = {
    "plumber": "plumber", "roofer": "roofer", "hvac": "HVAC company", "dentist": "dentist",
    "electrician": "electrician", "landscaper": "landscaper", "auto repair": "mechanic",
    "pest control": "pest control company",
}


class Writer(Protocol):
    name: str

    def write(self, place: dict, findings: list[Finding]) -> dict: ...


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def is_grounded(body: str, findings: list[Finding], place: dict) -> bool:
    """True when every number in the email appears in the evidence we hold."""
    allowed = set()
    for f in findings:
        allowed |= _numbers(f.evidence) | _numbers(f.fix)
    allowed |= _numbers(place.get("phone", ""))
    allowed |= {"1", "2", "3"}  # list numbering
    return _numbers(body) <= allowed


class TemplateWriter:
    name = "template"

    def write(self, place: dict, findings: list[Finding]) -> dict:
        gaps = top_gaps(findings)
        first = place["owner"]["first_name"]
        lines = [f"{i}. {g.evidence}. {g.fix}." for i, g in enumerate(gaps, start=1)]
        body = "\n".join([
            f"Hi {first},",
            "",
            f"I looked at {place['name']}'s Google listing and website this morning. "
            f"{len(gaps)} things stood out:",
            "",
            *lines,
            "",
            f"Each one is a quick fix, and together they help you show up when people near "
            f"{place['city']} search for a {TRADE_NOUN[place['trade']]}.",
            "",
            "Want the full one-page audit? It's free, no call needed.",
            "",
            SENDER["name"],
            SENDER["agency"],
            "",
            'Reply "no thanks" and I won\'t email again.',
        ])
        subject = f"{first}, {len(gaps)} quick fixes for {place['name']} on Google"
        return {
            "subject": subject,
            "body": body,
            "writer": self.name,
            "evidence_keys": [g.key for g in gaps],
        }


class ClaudeWriter:
    """Optional. Needs the anthropic package and ANTHROPIC_API_KEY."""
    name = "claude"

    def __init__(self, model: str = "claude-sonnet-4-5"):
        import anthropic  # imported lazily so the demo runs without it

        self.client = anthropic.Anthropic()
        self.model = model

    def write(self, place: dict, findings: list[Finding]) -> dict:
        gaps = top_gaps(findings)
        facts = "\n".join(f"- {g.evidence}. Fix: {g.fix}." for g in gaps)
        prompt = (
            "Write a short, friendly cold email (under 120 words) from a local SEO agency "
            f"to {place['owner']['first_name']}, owner of {place['name']} in {place['city']}. "
            "Use ONLY these facts, and do not add any other numbers or claims:\n"
            f"{facts}\nEnd with an offer of a free one-page audit and an easy opt-out line."
        )
        msg = self.client.messages.create(
            model=self.model, max_tokens=400, messages=[{"role": "user", "content": prompt}]
        )
        body = msg.content[0].text.strip()
        return {
            "subject": f"{len(gaps)} quick fixes for {place['name']} on Google",
            "body": body,
            "writer": self.name,
            "evidence_keys": [g.key for g in gaps],
        }


def pick_writer() -> Writer:
    if os.getenv("ANTHROPIC_API_KEY"):
        try:
            return ClaudeWriter()
        except Exception:  # missing package or bad key: stay on the template
            pass
    return TemplateWriter()


def write_draft(place: dict, findings: list[Finding], writer: Writer | None = None) -> dict:
    writer = writer or pick_writer()
    draft = writer.write(place, findings)
    if not is_grounded(draft["body"], findings, place):
        draft = TemplateWriter().write(place, findings)
        draft["note"] = "AI draft quoted numbers the audit never saw, so the template was used."
    return draft
