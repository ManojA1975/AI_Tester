# -*- coding: utf-8 -*-
"""
validation/database_validator.py
Validates SQLite databases (local, in-memory, or pulled from Android app storage via ADB):
schema constraints, foreign-key integrity, parameterized row assertions, and UI-to-DB sync.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


SAFE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass
class DBCheckResult:
    passed: bool
    check_name: str
    details: str
    rows: List[Dict[str, Any]] = field(default_factory=list)


class DatabaseValidator:
    """Validates SQLite persistence integrity and reconciles DB rows with expected UI state."""

    def __init__(self, db_path: str | Path = ":memory:", connection: Optional[sqlite3.Connection] = None):
        self.db_path = str(db_path)
        self._conn = connection
        self._owns_conn = connection is None

    def connect(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def close(self) -> None:
        if self._owns_conn and self._conn is not None:
            self._conn.close()
            self._conn = None

    @staticmethod
    def pull_android_db(device_manager, package_name: str, remote_db_name: str, local_dest: Path) -> Optional[Path]:
        """Pulls an app's private SQLite database via ADB run-as (debuggable builds)."""
        local_dest.parent.mkdir(parents=True, exist_ok=True)
        remote_tmp = f"/sdcard/{remote_db_name}"
        code, _, _ = device_manager.run_adb(
            ["shell", f"run-as {package_name} cp databases/{remote_db_name} {remote_tmp}"],
            timeout_sec=15,
        )
        if code != 0:
            return None
        p_code, _, _ = device_manager.run_adb(["pull", remote_tmp, str(local_dest)], timeout_sec=15)
        device_manager.run_adb(["shell", "rm", "-f", remote_tmp], timeout_sec=5)
        return local_dest if p_code == 0 and local_dest.exists() else None

    @staticmethod
    def _validate_ident(name: str) -> str:
        if not SAFE_IDENT_RE.match(name):
            raise ValueError(f"Unsafe SQL identifier rejected: {name!r}")
        return name

    def check_table_schema(self, table: str, expected_columns: Sequence[str]) -> DBCheckResult:
        tname = self._validate_ident(table)
        conn = self.connect()
        cur = conn.execute(f"PRAGMA table_info({tname})")
        cols = {row[1] for row in cur.fetchall()}
        missing = [c for c in expected_columns if c not in cols]
        if not cols:
            return DBCheckResult(False, f"schema:{tname}", f"Table '{tname}' does not exist.")
        if missing:
            return DBCheckResult(False, f"schema:{tname}", f"Missing columns in '{tname}': {missing}.")
        return DBCheckResult(True, f"schema:{tname}", f"Table '{tname}' has all {len(expected_columns)} expected columns.")

    def check_foreign_keys(self) -> DBCheckResult:
        conn = self.connect()
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        rows = [dict(zip(["table", "rowid", "parent", "fkid"], v)) for v in violations]
        ok = len(rows) == 0
        return DBCheckResult(
            ok,
            "foreign_key_integrity",
            "All foreign key references valid." if ok else f"Detected {len(rows)} foreign key violation(s).",
            rows=rows,
        )

    def assert_row_exists(self, table: str, filters: Dict[str, Any], min_count: int = 1, max_count: Optional[int] = None) -> DBCheckResult:
        tname = self._validate_ident(table)
        conn = self.connect()
        conn.row_factory = sqlite3.Row
        clauses = []
        params: List[Any] = []
        for col, val in filters.items():
            cname = self._validate_ident(col)
            if val is None:
                clauses.append(f"{cname} IS NULL")
            else:
                clauses.append(f"{cname} = ?")
                params.append(val)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = [dict(r) for r in conn.execute(f"SELECT * FROM {tname} {where_sql}", params).fetchall()]
        cnt = len(rows)
        ok = cnt >= min_count and (max_count is None or cnt <= max_count)
        return DBCheckResult(
            ok,
            f"row_assertion:{tname}",
            f"Found {cnt} matching row(s) in '{tname}' (expected min={min_count}, max={max_count}).",
            rows=rows,
        )

    def detect_duplicates(self, table: str, key_columns: Sequence[str]) -> DBCheckResult:
        tname = self._validate_ident(table)
        cols = [self._validate_ident(c) for c in key_columns]
        col_list = ", ".join(cols)
        conn = self.connect()
        conn.row_factory = sqlite3.Row
        sql = f"SELECT {col_list}, COUNT(*) AS dup_count FROM {tname} GROUP BY {col_list} HAVING COUNT(*) > 1"
        rows = [dict(r) for r in conn.execute(sql).fetchall()]
        ok = len(rows) == 0
        return DBCheckResult(
            ok,
            f"duplicates:{tname}",
            f"No duplicates on ({col_list})." if ok else f"Found {len(rows)} duplicate key group(s) on ({col_list}).",
            rows=rows,
        )
