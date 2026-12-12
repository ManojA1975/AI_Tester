# -*- coding: utf-8 -*-
"""
execution_recovery/parallel_executor.py
Concurrent Multi-Device / Multi-Worker Test Executor with per-worker isolation,
timeout & exception capture, fail-fast abort, and speedup metrics.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class ParallelRunSummary:
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    wall_time_sec: float
    sum_task_time_sec: float
    speedup_factor: float
    results: List[Dict[str, Any]] = field(default_factory=list)
    errors: Dict[str, str] = field(default_factory=dict)


class ParallelExecutor:
    """Runs sharded device queues or independent test suites concurrently with thread-safe guards."""

    def __init__(self, max_workers: int = 4, fail_fast: bool = False):
        self.max_workers = max(1, max_workers)
        self.fail_fast = fail_fast

    def execute_sharded(
        self,
        device_shards: Dict[str, List[Dict[str, Any]]],
        run_case_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]],
    ) -> ParallelRunSummary:
        """Executes each device shard sequentially on its own thread, across all devices in parallel."""
        active_shards = {dev: cases for dev, cases in device_shards.items() if cases}
        total_cases = sum(len(c) for c in active_shards.values())
        if total_cases == 0:
            return ParallelRunSummary(0, 0, 0, 0.0, 0.0, 1.0)

        abort_event = threading.Event()
        all_results: List[Dict[str, Any]] = []
        errors: Dict[str, str] = {}
        lock = threading.Lock()
        t_start = time.perf_counter()

        def _worker(device_id: str, queue: List[Dict[str, Any]]) -> None:
            for tc in queue:
                if abort_event.is_set():
                    break
                tid = str(tc.get("Test Case ID") or tc.get("test_case_id") or "UNKNOWN")
                c_t0 = time.perf_counter()
                try:
                    res = run_case_fn(device_id, tc)
                    res.setdefault("device_serial", device_id)
                    res.setdefault("duration_sec", round(time.perf_counter() - c_t0, 3))
                    with lock:
                        all_results.append(res)
                    if self.fail_fast and str(res.get("status", "")).upper() == "FAIL":
                        abort_event.set()
                except Exception as exc:
                    err_msg = str(exc)
                    with lock:
                        errors[tid] = err_msg
                        all_results.append({
                            "test_case_id": tid,
                            "device_serial": device_id,
                            "status": "FAIL",
                            "actual_result": f"Worker exception: {err_msg}",
                            "duration_sec": round(time.perf_counter() - c_t0, 3),
                        })
                    if self.fail_fast:
                        abort_event.set()

        workers = min(self.max_workers, len(active_shards))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_worker, dev, q) for dev, q in active_shards.items()]
            for fut in as_completed(futures):
                fut.result()

        wall = max(0.0001, time.perf_counter() - t_start)
        task_sum = sum(float(r.get("duration_sec", 0.0) or 0.0) for r in all_results)
        failed = sum(1 for r in all_results if str(r.get("status", "")).upper() == "FAIL")
        return ParallelRunSummary(
            total_tasks=total_cases,
            completed_tasks=len(all_results),
            failed_tasks=failed,
            wall_time_sec=round(wall, 3),
            sum_task_time_sec=round(task_sum, 3),
            speedup_factor=round(task_sum / wall, 2) if task_sum > 0 else 1.0,
            results=all_results,
            errors=errors,
        )
