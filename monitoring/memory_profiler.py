# -*- coding: utf-8 -*-
"""
monitoring/memory_profiler.py
Parses Android `dumpsys meminfo` snapshots and performs linear-regression slope
and spike leak detection over multi-step mobile test execution.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class MemorySnapshot:
    timestamp: float
    label: str
    total_pss_kb: int
    native_heap_kb: int = 0
    dalvik_heap_kb: int = 0
    views: int = 0
    activities: int = 0


@dataclass
class LeakAnalysis:
    suspected_leak: bool
    sample_count: int
    start_pss_kb: int
    end_pss_kb: int
    delta_kb: int
    slope_kb_per_sample: float
    peak_pss_kb: int
    reason: str


class MemoryProfiler:
    """Profiles Android process memory footprint and flags sustained upward leak trends."""

    TOTAL_PSS_RE = re.compile(r"TOTAL\s+PSS:\s+(\d+)|TOTAL:\s+(\d+)", re.I)
    NATIVE_RE = re.compile(r"Native Heap\s+(\d+)")
    DALVIK_RE = re.compile(r"Dalvik Heap\s+(\d+)")
    VIEWS_RE = re.compile(r"Views:\s*(\d+)")
    ACTIVITIES_RE = re.compile(r"Activities:\s*(\d+)")

    def __init__(self, leak_slope_threshold_kb: float = 2048.0, ceiling_mb: float = 512.0):
        self.leak_slope_threshold_kb = leak_slope_threshold_kb
        self.ceiling_kb = int(ceiling_mb * 1024)
        self.samples: List[MemorySnapshot] = []

    @classmethod
    def parse_meminfo(cls, raw_output: str, label: str = "sample") -> MemorySnapshot:
        text = raw_output or ""
        total_pss = 0
        if m := cls.TOTAL_PSS_RE.search(text):
            total_pss = int(m.group(1) or m.group(2) or 0)
        native = int(m.group(1)) if (m := cls.NATIVE_RE.search(text)) else 0
        dalvik = int(m.group(1)) if (m := cls.DALVIK_RE.search(text)) else 0
        views = int(m.group(1)) if (m := cls.VIEWS_RE.search(text)) else 0
        activities = int(m.group(1)) if (m := cls.ACTIVITIES_RE.search(text)) else 0
        return MemorySnapshot(
            timestamp=time.time(),
            label=label,
            total_pss_kb=total_pss,
            native_heap_kb=native,
            dalvik_heap_kb=dalvik,
            views=views,
            activities=activities,
        )

    def add_sample(self, snapshot: MemorySnapshot) -> None:
        self.samples.append(snapshot)

    def sample_device(self, device_manager, package_name: str, label: str = "step") -> MemorySnapshot:
        _, out, _ = device_manager.run_adb(["shell", "dumpsys", "meminfo", package_name], timeout_sec=12)
        snap = self.parse_meminfo(out, label=label)
        self.samples.append(snap)
        return snap

    def analyze_leaks(self) -> LeakAnalysis:
        """Uses least-squares linear regression slope on PSS samples to separate steady cache from leaks."""
        if len(self.samples) < 2:
            val = self.samples[0].total_pss_kb if self.samples else 0
            return LeakAnalysis(False, len(self.samples), val, val, 0, 0.0, val, "Insufficient samples (<2) for trend analysis.")

        ys = [float(s.total_pss_kb) for s in self.samples]
        n = len(ys)
        xs = [float(i) for i in range(n)]
        x_mean = sum(xs) / n
        y_mean = sum(ys) / n
        denom = sum((x - x_mean) ** 2 for x in xs) or 1.0
        slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys)) / denom

        start_pss = int(ys[0])
        end_pss = int(ys[-1])
        peak = int(max(ys))
        delta = end_pss - start_pss

        # Leak suspected if slope exceeds threshold AND net upward climb persists (>= 3 samples) or ceiling breached
        ceiling_hit = peak > self.ceiling_kb
        monotonic_trend = slope >= self.leak_slope_threshold_kb and n >= 3 and delta > 0
        suspected = ceiling_hit or monotonic_trend

        if ceiling_hit:
            reason = f"Peak PSS {peak / 1024:.1f} MB exceeded ceiling {self.ceiling_kb / 1024:.1f} MB."
        elif monotonic_trend:
            reason = f"Sustained memory growth trend: +{slope:.1f} KB/sample (total delta +{delta} KB)."
        else:
            reason = f"Memory stable: slope {slope:.1f} KB/sample, peak {peak / 1024:.1f} MB."

        return LeakAnalysis(
            suspected_leak=suspected,
            sample_count=n,
            start_pss_kb=start_pss,
            end_pss_kb=end_pss,
            delta_kb=delta,
            slope_kb_per_sample=round(slope, 2),
            peak_pss_kb=peak,
            reason=reason,
        )
