# -*- coding: utf-8 -*-
"""
bug_detection/regression_engine.py
Compares baseline vs current test execution runs to flag new regressions, fixed bugs,
persistent failures, flakiness swings, and automated release-gate verdicts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence


@dataclass
class RegressionDiffItem:
    test_id: str
    transition: str  # NEW_REGRESSION, FIXED_PROGRESSION, PERSISTENT_FAILURE, STABLE_PASS, NEWLY_BLOCKED, NEW_TEST
    baseline_status: str
    current_status: str
    priority: str
    details: str


@dataclass
class RegressionReport:
    release_gate_passed: bool
    summary_counts: Dict[str, int]
    pass_rate_baseline_pct: float
    pass_rate_current_pct: float
    pass_rate_delta_pct: float
    regressions: List[RegressionDiffItem] = field(default_factory=list)
    fixed: List[RegressionDiffItem] = field(default_factory=list)
    persistent_failures: List[RegressionDiffItem] = field(default_factory=list)
    gate_reasons: List[str] = field(default_factory=list)


class RegressionEngine:
    """Version-to-version QA regression comparator and release-gate evaluator."""

    def __init__(self, allow_p0_regressions: int = 0, max_pass_rate_drop_pct: float = 2.0):
        self.allow_p0_regressions = allow_p0_regressions
        self.max_pass_rate_drop_pct = max_pass_rate_drop_pct

    @staticmethod
    def _norm_status(row: Dict[str, Any]) -> str:
        return str(row.get("status") or row.get("Execution Status") or "NOT RUN").strip().upper()

    @staticmethod
    def _tid(row: Dict[str, Any]) -> str:
        return str(row.get("test_case_id") or row.get("Test Case ID") or row.get("id") or "")

    def compare_runs(
        self,
        baseline_results: Sequence[Dict[str, Any]],
        current_results: Sequence[Dict[str, Any]],
    ) -> RegressionReport:
        base_map = {self._tid(r): r for r in baseline_results if self._tid(r)}
        cur_map = {self._tid(r): r for r in current_results if self._tid(r)}

        counts = {
            "NEW_REGRESSION": 0,
            "FIXED_PROGRESSION": 0,
            "PERSISTENT_FAILURE": 0,
            "STABLE_PASS": 0,
            "NEWLY_BLOCKED": 0,
            "NEW_TEST": 0,
        }
        regressions: List[RegressionDiffItem] = []
        fixed: List[RegressionDiffItem] = []
        persistent: List[RegressionDiffItem] = []

        for tid, cur in cur_map.items():
            c_stat = self._norm_status(cur)
            prio = str(cur.get("priority") or cur.get("Priority") or "P1").upper()
            base = base_map.get(tid)
            if base is None:
                counts["NEW_TEST"] += 1
                continue
            b_stat = self._norm_status(base)

            if b_stat == "PASS" and c_stat == "FAIL":
                item = RegressionDiffItem(
                    tid, "NEW_REGRESSION", b_stat, c_stat, prio,
                    str(cur.get("actual_result") or cur.get("Actual Result") or "Regressed in current build."),
                )
                regressions.append(item)
                counts["NEW_REGRESSION"] += 1
            elif b_stat == "FAIL" and c_stat == "PASS":
                item = RegressionDiffItem(tid, "FIXED_PROGRESSION", b_stat, c_stat, prio, "Previously failing test now passes.")
                fixed.append(item)
                counts["FIXED_PROGRESSION"] += 1
            elif b_stat == "FAIL" and c_stat == "FAIL":
                item = RegressionDiffItem(
                    tid, "PERSISTENT_FAILURE", b_stat, c_stat, prio,
                    str(cur.get("actual_result") or "Still failing."),
                )
                persistent.append(item)
                counts["PERSISTENT_FAILURE"] += 1
            elif b_stat == "PASS" and c_stat == "PASS":
                counts["STABLE_PASS"] += 1
            elif c_stat == "BLOCKED" and b_stat != "BLOCKED":
                counts["NEWLY_BLOCKED"] += 1

        base_pass_pct = (sum(1 for r in baseline_results if self._norm_status(r) == "PASS") / max(1, len(baseline_results))) * 100.0
        cur_pass_pct = (sum(1 for r in current_results if self._norm_status(r) == "PASS") / max(1, len(current_results))) * 100.0
        delta = round(cur_pass_pct - base_pass_pct, 2)

        p0_reg = sum(1 for r in regressions if r.priority in ("P0", "HIGH", "CRITICAL"))
        gate_reasons: List[str] = []
        if p0_reg > self.allow_p0_regressions:
            gate_reasons.append(f"Blocked: {p0_reg} high/P0 regression(s) introduced (limit={self.allow_p0_regressions}).")
        if delta < -self.max_pass_rate_drop_pct:
            gate_reasons.append(f"Blocked: pass rate dropped by {abs(delta):.2f}% (> allowed {self.max_pass_rate_drop_pct}%).")

        return RegressionReport(
            release_gate_passed=len(gate_reasons) == 0,
            summary_counts=counts,
            pass_rate_baseline_pct=round(base_pass_pct, 2),
            pass_rate_current_pct=round(cur_pass_pct, 2),
            pass_rate_delta_pct=delta,
            regressions=regressions,
            fixed=fixed,
            persistent_failures=persistent,
            gate_reasons=gate_reasons,
        )
