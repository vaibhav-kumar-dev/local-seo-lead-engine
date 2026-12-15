"""Retry with backoff, and a run log that records every attempt."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, TypeVar

T = TypeVar("T")


class TransientError(Exception):
    """Timeouts, rate limits, 5xx: worth another try."""


@dataclass
class RunLog:
    events: list[dict] = field(default_factory=list)
    clock: Callable[[], float] = time.monotonic

    def add(self, step: str, level: str, message: str, **extra) -> None:
        self.events.append({"step": step, "level": level, "message": message, **extra})


def with_retry(fn: Callable[[], T], *, log: RunLog, step: str, attempts: int = 3,
               base_delay: float = 0.5, sleep: Callable[[float], None] = time.sleep) -> T:
    """Call ``fn``; on TransientError wait 0.5 s, 1 s, 2 s... then give up and alert."""
    for n in range(1, attempts + 1):
        try:
            return fn()
        except TransientError as exc:
            if n == attempts:
                log.add(step, "alert", f"Gave up after {attempts} tries: {exc}")
                raise
            delay = base_delay * 2 ** (n - 1)
            log.add(step, "retry", f"Try {n} failed ({exc}), retrying in {delay:g} s")
            sleep(delay)
    raise AssertionError("unreachable")
