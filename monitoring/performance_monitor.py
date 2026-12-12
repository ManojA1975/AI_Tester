# -*- coding: utf-8 -*-
"""
monitoring/performance_monitor.py
Tracks action/API latency percentiles (p50/p95/p99), Android launch timing (am start -W),
and parses `dumpsys gfxinfo` frame-rendering jank metrics.
"""

from __future__ import annotations

import math
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional


@dataclass
class GfxStats:
    total_frames: int = 0
    janky_frames: int = 0
    jank_pct: float = 0.0
    p50_ms: float = 0.0
    p90_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0


class PerformanceMonitor:
    """Collects runtime operation timings and Android frame/launch performance metrics."""

    TOTAL_FRAMES_RE = re.compile(r"Total frames rendered:\s*(\d+)")
    JANKY_RE = re.compile(r"Janky frames:\s*(\d+)\s*\(([\d.]+)%\)")
    PCT_RE = re.compile(r"(\d+)th percentile:\s*(\d+)ms")
    LAUNCH_TOTAL_RE = re.compile(r"TotalTime:\s*(\d+)")

    def __init__(self, sla_ms: float = 2000.0):
        self.sla_ms = sla_ms
        self._timings: Dict[str, List[float]] = {}

    @contextmanager
    def measure(self, label: str) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.record_latency(label, elapsed_ms)

    def record_latency(self, label: str, duration_ms: float) -> None:
        self._timings.setdefault(label, []).append(float(duration_ms))

    @staticmethod
    def percentile(values: List[float], pct: float) -> float:
        if not values:
            return 0.0
        s = sorted(values)
        idx = min(len(s) - 1, max(0, math.ceil((pct / 100.0) * len(s)) - 1))
        return round(s[idx], 2)

    def summarize(self) -> Dict[str, Any]:
        summary: Dict[str, Any] = {}
        breaches = 0
        for label, vals in self._timings.items():
            p95 = self.percentile(vals, 95)
            if p95 > self.sla_ms:
                breaches += 1
            summary[label] = {
                "count": len(vals),
                "min_ms": round(min(vals), 2),
                "max_ms": round(max(vals), 2),
                "p50_ms": self.percentile(vals, 50),
                "p95_ms": p95,
                "p99_ms": self.percentile(vals, 99),
                "sla_passed": p95 <= self.sla_ms,
            }
        return {"operations": summary, "sla_ms": self.sla_ms, "sla_breaches": breaches}

    @classmethod
    def parse_gfxinfo(cls, raw_output: str) -> GfxStats:
        stats = GfxStats()
        if m := cls.TOTAL_FRAMES_RE.search(raw_output or ""):
            stats.total_frames = int(m.group(1))
        if m := cls.JANKY_RE.search(raw_output or ""):
            stats.janky_frames = int(m.group(1))
            stats.jank_pct = float(m.group(2))
        for m in cls.PCT_RE.finditer(raw_output or ""):
            p, val = int(m.group(1)), float(m.group(2))
            if p == 50:
                stats.p50_ms = val
            elif p == 90:
                stats.p90_ms = val
            elif p == 95:
                stats.p95_ms = val
            elif p == 99:
                stats.p99_ms = val
        return stats

    def sample_device_gfxinfo(self, device_manager, package_name: str) -> GfxStats:
        _, out, _ = device_manager.run_adb(["shell", "dumpsys", "gfxinfo", package_name], timeout_sec=12)
        return self.parse_gfxinfo(out)

    def measure_cold_launch_ms(self, device_manager, package_name: str, activity: str) -> Optional[int]:
        device_manager.force_stop_app(package_name)
        code, out, _ = device_manager.run_adb(["shell", "am", "start", "-W", "-S", f"{package_name}/{activity}"], timeout_sec=20)
        if code != 0:
            return None
        m = self.LAUNCH_TOTAL_RE.search(out)
        if not m:
            return None
        ms = int(m.group(1))
        self.record_latency("cold_launch", float(ms))
        return ms
