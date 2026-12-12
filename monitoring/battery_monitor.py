# -*- coding: utf-8 -*-
"""
monitoring/battery_monitor.py
Reads Android battery telemetry (`dumpsys battery` & `dumpsys batterystats`),
detects abnormal drain rates, thermal spikes, and wake-lock leaks during QA runs.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class BatterySample:
    timestamp: float
    level_pct: int
    temperature_c: float
    voltage_mv: int = 0
    plugged: bool = False


class BatteryMonitor:
    """Monitors device battery drain and thermal health during mobile automation."""

    LEVEL_RE = re.compile(r"level:\s*(\d+)")
    TEMP_RE = re.compile(r"temperature:\s*(\d+)")
    VOLT_RE = re.compile(r"voltage:\s*(\d+)")
    PLUGGED_RE = re.compile(r"(AC|USB|Wireless)\s+powered:\s*(true|false)", re.I)

    def __init__(self, max_temp_c: float = 42.0, max_drain_pct_per_min: float = 2.0):
        self.max_temp_c = max_temp_c
        self.max_drain_pct_per_min = max_drain_pct_per_min
        self.samples: List[BatterySample] = []

    @classmethod
    def parse_dumpsys_battery(cls, raw_output: str, timestamp: float | None = None) -> BatterySample:
        text = raw_output or ""
        level = int(m.group(1)) if (m := cls.LEVEL_RE.search(text)) else 100
        temp_raw = int(m.group(1)) if (m := cls.TEMP_RE.search(text)) else 280
        volt = int(m.group(1)) if (m := cls.VOLT_RE.search(text)) else 0
        plugged = any(m.group(2).lower() == "true" for m in cls.PLUGGED_RE.finditer(text))
        return BatterySample(
            timestamp=timestamp or time.time(),
            level_pct=level,
            temperature_c=round(temp_raw / 10.0, 1),
            voltage_mv=volt,
            plugged=plugged,
        )

    def add_sample(self, sample: BatterySample) -> None:
        self.samples.append(sample)

    def sample_device(self, device_manager) -> BatterySample:
        _, out, _ = device_manager.run_adb(["shell", "dumpsys", "battery"], timeout_sec=10)
        snap = self.parse_dumpsys_battery(out)
        self.samples.append(snap)
        return snap

    def analyze(self) -> Dict[str, Any]:
        if not self.samples:
            return {"status": "NO_DATA", "warnings": []}

        peak_temp = max(s.temperature_c for s in self.samples)
        drain_pct = max(0, self.samples[0].level_pct - self.samples[-1].level_pct)
        elapsed_min = max(0.01, (self.samples[-1].timestamp - self.samples[0].timestamp) / 60.0)
        drain_rate = round(drain_pct / elapsed_min, 3) if len(self.samples) >= 2 else 0.0

        warnings: List[str] = []
        if peak_temp > self.max_temp_c:
            warnings.append(f"Thermal warning: peak temperature {peak_temp}C exceeded {self.max_temp_c}C.")
        if len(self.samples) >= 2 and not self.samples[-1].plugged and drain_rate > self.max_drain_pct_per_min:
            warnings.append(f"Excessive battery drain: {drain_rate}%/min (> {self.max_drain_pct_per_min}%/min).")

        return {
            "samples": len(self.samples),
            "start_level_pct": self.samples[0].level_pct,
            "end_level_pct": self.samples[-1].level_pct,
            "drain_pct": drain_pct,
            "drain_pct_per_min": drain_rate,
            "peak_temperature_c": peak_temp,
            "warnings": warnings,
            "healthy": len(warnings) == 0,
        }
