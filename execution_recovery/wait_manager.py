# -*- coding: utf-8 -*-
"""
execution_recovery/wait_manager.py
Adaptive, polling-efficient waiting primitives replacing arbitrary sleeps:
condition polling, UI XML quiescence stabilization, element readiness, and text-change waits.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass
class WaitOutcome:
    satisfied: bool
    elapsed_ms: float
    polls: int
    value: Any = None
    reason: str = ""


class WaitManager:
    """Smart adaptive waiter with exponential poll interval ramp-up and telemetry."""

    def __init__(self, default_timeout_sec: float = 10.0, initial_poll_sec: float = 0.25, max_poll_sec: float = 1.5):
        self.default_timeout_sec = default_timeout_sec
        self.initial_poll_sec = initial_poll_sec
        self.max_poll_sec = max_poll_sec

    def wait_until(
        self,
        condition_fn: Callable[[], Any],
        timeout_sec: Optional[float] = None,
        poll_sec: Optional[float] = None,
        description: str = "condition",
    ) -> WaitOutcome:
        timeout = self.default_timeout_sec if timeout_sec is None else timeout_sec
        interval = self.initial_poll_sec if poll_sec is None else poll_sec
        start = time.monotonic()
        deadline = start + max(0.0, timeout)
        polls = 0
        last_exc = ""

        while True:
            polls += 1
            try:
                val = condition_fn()
                if val:
                    return WaitOutcome(True, round((time.monotonic() - start) * 1000.0, 2), polls, val, f"{description} satisfied.")
            except Exception as exc:
                last_exc = str(exc)

            now = time.monotonic()
            if now >= deadline:
                msg = f"Timed out after {timeout:.2f}s waiting for {description}" + (f" ({last_exc})" if last_exc else ".")
                return WaitOutcome(False, round((now - start) * 1000.0, 2), polls, None, msg)

            sleep_for = min(interval, max(0.0, deadline - now))
            if sleep_for > 0:
                time.sleep(sleep_for)
            interval = min(self.max_poll_sec, interval * 1.25)

    def wait_for_ui_idle(
        self,
        get_hierarchy_fn: Callable[[], str],
        quiet_polls: int = 2,
        timeout_sec: float = 8.0,
        poll_sec: float = 0.2,
    ) -> WaitOutcome:
        """Waits until consecutive UI XML hierarchy snapshots produce identical hashes."""
        state = {"last_hash": "", "stable_count": 0}

        def _is_idle() -> bool:
            xml_text = get_hierarchy_fn() or ""
            if not xml_text.strip():
                state["stable_count"] = 0
                return False
            h = hashlib.md5(xml_text.encode("utf-8", errors="replace")).hexdigest()
            if h == state["last_hash"]:
                state["stable_count"] += 1
            else:
                state["last_hash"] = h
                state["stable_count"] = 1
            return state["stable_count"] >= quiet_polls

        return self.wait_until(_is_idle, timeout_sec=timeout_sec, poll_sec=poll_sec, description="UI hierarchy quiescence")

    def wait_for_text_change(
        self,
        get_text_fn: Callable[[], str],
        previous_text: str,
        timeout_sec: float = 10.0,
    ) -> WaitOutcome:
        return self.wait_until(
            lambda: (t := (get_text_fn() or "").strip()) and t != previous_text.strip() and t,
            timeout_sec=timeout_sec,
            description="text content change",
        )
