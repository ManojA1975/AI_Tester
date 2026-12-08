# -*- coding: utf-8 -*-
"""
test_executor/test_runner.py
Universal Test Suite Dispatcher executing generated test cases and logging defects.
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

from core.input_collector import InteractiveInputCollector
from core.models import AppModel
from .execution_engine import ExecutionEngine

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestRunner:
    __test__ = False

    def __init__(
        self,
        app_model: Optional[AppModel] = None,
        serial: Optional[str] = None,
        engine: Optional[ExecutionEngine] = None,
        input_collector: Optional[InteractiveInputCollector] = None,
        driver=None,
        evidence_dir: Optional[Path] = None,
        output_base_dir: Optional[Path] = None,
        mock_mode: bool = False,
    ):
        self.output_base = output_base_dir or PROJECT_ROOT
        self.engine = engine or ExecutionEngine(
            app_model=app_model,
            serial=serial,
            driver=driver,
            input_collector=input_collector,
            evidence_dir=evidence_dir,
            mock_mode=mock_mode,
        )
        self.results: List[Dict[str, Any]] = []

    def run_suite(self, test_cases: List[Dict[str, Any]], test_type: Optional[str] = None) -> List[Dict[str, Any]]:
        if test_type:
            suite = [tc for tc in test_cases if tc.get("Test Type", "").lower() == test_type.lower()]
        else:
            suite = test_cases

        self.results = []
        self.engine.start()
        try:
            for idx, tc in enumerate(suite, 1):
                print(f"[TestRunner] [{idx}/{len(suite)}] {tc.get('Test Case ID')}: {tc.get('Test Scenario', '')[:65]}...", flush=True)
                res = self.engine.execute_test_case(tc)
                self.results.append(res)
                print(f"             -> {res['status']}", flush=True)
        finally:
            self.engine.stop()

        # Persist defect log cleanly
        defects = [
            {
                "defect_id": r["defect_id"],
                "test_case_id": r["test_case_id"],
                "module": r["module"],
                "screen_id": r.get("screen_id", ""),
                "scenario": r["scenario"],
                "expected_result": r["expected"],
                "actual_result": r["actual_result"],
                "evidence_path": r["evidence_path"],
                "xml_path": r.get("xml_path", ""),
                "status": "OPEN",
            }
            for r in self.results
            if r.get("status") == "FAIL"
        ]
        defects_file = self.output_base / "defects" / "defects.json"
        defects_file.parent.mkdir(parents=True, exist_ok=True)
        defects_file.write_text(json.dumps({"schema_version": "3.0", "defects": defects}, indent=2), encoding="utf-8")

        run_file = self.output_base / "reports" / "execution" / f"run_{int(time.time())}.json"
        run_file.parent.mkdir(parents=True, exist_ok=True)
        run_file.write_text(json.dumps(self.results, indent=2), encoding="utf-8")
        return self.results
