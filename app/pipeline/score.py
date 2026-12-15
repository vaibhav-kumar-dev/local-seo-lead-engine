"""Turns audit results into a prospect ranking."""
from __future__ import annotations

from .audit import Finding, summary

HOT, WARM, COOL = "hot", "warm", "cool"


def tier(opportunity: int) -> str:
    """Bigger gaps mean more to fix, which makes a better prospect."""
    if opportunity >= 45:
        return HOT
    if opportunity >= 25:
        return WARM
    return COOL


def top_gaps(findings: list[Finding], n: int = 3) -> list[Finding]:
    """The failed checks worth the most points, biggest first."""
    failed = [f for f in findings if not f.passed]
    return sorted(failed, key=lambda f: (-f.weight, f.key))[:n]


def rank(findings: list[Finding]) -> dict:
    s = summary(findings)
    return {**s, "tier": tier(s["opportunity"])}
