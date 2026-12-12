# -*- coding: utf-8 -*-
"""
execution_recovery/test_scheduler.py
Dependency-respecting, risk-and-history-prioritized Test Scheduler with
Longest-Processing-Time (LPT) device sharding for parallel test execution.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set

from intelligence.dependency_analyzer import DependencyAnalyzer
from .test_history import TestHistoryStore


@dataclass
class ScheduledBatch:
    ordered_cases: List[Dict[str, Any]]
    device_shards: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    estimated_total_sec: float = 0.0
    estimated_parallel_makespan_sec: float = 0.0


class TestScheduler:
    __test__ = False
    """Schedules tests for fail-fast feedback while honoring prerequisites and device parallelism."""

    PRIORITY_WEIGHTS = {"P0": 40.0, "CRITICAL": 40.0, "P1": 25.0, "HIGH": 25.0, "P2": 10.0, "P3": 5.0}

    def __init__(self, history_store: Optional[TestHistoryStore] = None, dependency_analyzer: Optional[DependencyAnalyzer] = None):
        self.history = history_store
        self.dep_analyzer = dependency_analyzer or DependencyAnalyzer()

    def _score_case(self, tc: Dict[str, Any], impacted_ids: Set[str]) -> float:
        tid = str(tc.get("Test Case ID") or tc.get("test_case_id") or "")
        prio = str(tc.get("Priority") or tc.get("priority") or "P1").upper()
        score = self.PRIORITY_WEIGHTS.get(prio, 15.0)
        score += float(tc.get("risk_score", 0.0) or 0.0) * 2.0
        if tid in impacted_ids:
            score += 30.0
        if self.history is not None and tid:
            health = self.history.get_test_health(tid)
            if health.last_status == "FAIL":
                score += 25.0
            score += health.flakiness_score * 10.0
        return round(score, 2)

    def _estimate_duration(self, tc: Dict[str, Any]) -> float:
        tid = str(tc.get("Test Case ID") or tc.get("test_case_id") or "")
        if self.history is not None and tid:
            h = self.history.get_test_health(tid)
            if h.avg_duration_sec > 0:
                return h.avg_duration_sec
        return float(tc.get("estimated_sec", 4.0) or 4.0)

    def schedule(
        self,
        test_cases: Sequence[Dict[str, Any]],
        device_serials: Sequence[str] = ("default_device",),
        impacted_ids: Optional[Set[str]] = None,
    ) -> ScheduledBatch:
        impact = impacted_ids or set()
        cases = [dict(tc) for tc in test_cases]
        dep_plan = self.dep_analyzer.analyze_test_dependencies(cases)

        id_to_case: Dict[str, Dict[str, Any]] = {}
        for tc in cases:
            tid = str(tc.get("Test Case ID") or tc.get("test_case_id") or "")
            if tid:
                tc["_schedule_score"] = self._score_case(tc, impact)
                tc["_est_sec"] = self._estimate_duration(tc)
                id_to_case[tid] = tc

        # Kahn order modulated by highest _schedule_score among ready nodes
        by_order = [id_to_case[tid] for tid in dep_plan.ordered_ids if tid in id_to_case]
        # Respect dependency graph: sort within same topological depth by descending _schedule_score
        by_order.sort(key=lambda tc: (dep_plan.depths.get(str(tc.get("Test Case ID") or tc.get("test_case_id")), 0), -tc["_schedule_score"]))

        serials = list(device_serials) or ["default_device"]
        shards: Dict[str, List[Dict[str, Any]]] = {s: [] for s in serials}
        loads: List[tuple[float, int, str]] = [(0.0, idx, s) for idx, s in enumerate(serials)]
        heapq.heapify(loads)

        # Keep dependency chains intact on single device when depends_on exists, else balance by LPT load
        assigned_device: Dict[str, str] = {}
        device_time: Dict[str, float] = {s: 0.0 for s in serials}

        for tc in by_order:
            tid = str(tc.get("Test Case ID") or tc.get("test_case_id") or "")
            deps = [str(d) for d in tc.get("depends_on", []) if str(d) in assigned_device]
            if deps:
                target_dev = assigned_device[deps[0]]
            else:
                load, idx, target_dev = heapq.heappop(loads)
                heapq.heappush(loads, (load + tc["_est_sec"], idx, target_dev))
            shards[target_dev].append(tc)
            assigned_device[tid] = target_dev
            device_time[target_dev] += tc["_est_sec"]

        total_sec = round(sum(tc["_est_sec"] for tc in by_order), 2)
        makespan = round(max(device_time.values()) if device_time else 0.0, 2)
        return ScheduledBatch(
            ordered_cases=by_order,
            device_shards=shards,
            estimated_total_sec=total_sec,
            estimated_parallel_makespan_sec=makespan,
        )
