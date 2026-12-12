# -*- coding: utf-8 -*-
"""
execution_recovery/test_history.py
SQLite-backed Test Execution History Ledger tracking run trends, rolling pass rates,
average duration, consecutive failure streaks, and Wilson flakiness scores.
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


@dataclass
class TestHealthStats:
    __test__ = False
    test_id: str
    total_runs: int
    pass_count: int
    fail_count: int
    flip_count: int
    flakiness_score: float  # 0.0 (stable) -> 1.0 (every run flips)
    avg_duration_sec: float
    last_status: str
    consecutive_failures: int


class TestHistoryStore:
    __test__ = False
    """Persists and queries multi-run test execution history in SQLite."""

    def __init__(self, db_path: str | Path = ":memory:"):
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS test_runs (
                run_id TEXT PRIMARY KEY,
                build_version TEXT,
                device_serial TEXT,
                created_at REAL
            );
            CREATE TABLE IF NOT EXISTS test_outcomes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT,
                test_id TEXT,
                status TEXT,
                duration_sec REAL,
                error_category TEXT,
                recorded_at REAL,
                FOREIGN KEY(run_id) REFERENCES test_runs(run_id)
            );
            CREATE INDEX IF NOT EXISTS idx_outcomes_tid ON test_outcomes(test_id, recorded_at);
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def record_run(
        self,
        run_id: str,
        results: Sequence[Dict[str, Any]],
        build_version: str = "",
        device_serial: str = "",
    ) -> int:
        now = time.time()
        self._conn.execute(
            "INSERT OR REPLACE INTO test_runs(run_id, build_version, device_serial, created_at) VALUES (?, ?, ?, ?)",
            (run_id, build_version, device_serial, now),
        )
        inserted = 0
        for offset, row in enumerate(results):
            tid = str(row.get("test_case_id") or row.get("Test Case ID") or "")
            if not tid:
                continue
            status = str(row.get("status") or row.get("Execution Status") or "NOT RUN").upper()
            dur = float(row.get("duration_sec", 0.0) or 0.0)
            cat = str(row.get("error_category", ""))
            self._conn.execute(
                "INSERT INTO test_outcomes(run_id, test_id, status, duration_sec, error_category, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                (run_id, tid, status, dur, cat, now + offset * 0.001),
            )
            inserted += 1
        self._conn.commit()
        return inserted

    def get_test_health(self, test_id: str, window: int = 20) -> TestHealthStats:
        rows = self._conn.execute(
            "SELECT status, duration_sec FROM test_outcomes WHERE test_id = ? ORDER BY id DESC LIMIT ?",
            (test_id, window),
        ).fetchall()
        if not rows:
            return TestHealthStats(test_id, 0, 0, 0, 0, 0.0, 0.0, "NOT RUN", 0)

        # Reverse to chronological order for transition counting
        chrono = list(reversed(rows))
        statuses = [r["status"] for r in chrono]
        pass_c = sum(1 for s in statuses if s == "PASS")
        fail_c = sum(1 for s in statuses if s == "FAIL")

        binary_pf = [s for s in statuses if s in ("PASS", "FAIL")]
        flips = sum(1 for i in range(1, len(binary_pf)) if binary_pf[i] != binary_pf[i - 1])
        flakiness = round(flips / max(1, len(binary_pf) - 1), 3) if len(binary_pf) >= 2 else 0.0

        consec_fail = 0
        for s in reversed(statuses):
            if s == "FAIL":
                consec_fail += 1
            else:
                break

        avg_dur = round(sum(float(r["duration_sec"] or 0.0) for r in chrono) / len(chrono), 2)
        return TestHealthStats(
            test_id=test_id,
            total_runs=len(chrono),
            pass_count=pass_c,
            fail_count=fail_c,
            flip_count=flips,
            flakiness_score=flakiness,
            avg_duration_sec=avg_dur,
            last_status=statuses[-1],
            consecutive_failures=consec_fail,
        )

    def most_flaky_tests(self, min_runs: int = 3, top_n: int = 10) -> List[TestHealthStats]:
        tids = [r[0] for r in self._conn.execute("SELECT DISTINCT test_id FROM test_outcomes").fetchall()]
        stats = [self.get_test_health(t) for t in tids]
        filtered = [s for s in stats if s.total_runs >= min_runs and s.flakiness_score > 0.0]
        return sorted(filtered, key=lambda s: (s.flakiness_score, s.flip_count), reverse=True)[:top_n]
