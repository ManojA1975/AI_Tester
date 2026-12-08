# -*- coding: utf-8 -*-
"""Universal Performance & Step Timing Test Suite."""

from test_executor import TestRunner
from test_case_writer import TestCaseGenerator
from test_types.conftest import MockAppDriver


def test_execution_records_per_test_duration(synthetic_app_model, tmp_path):
    cases = TestCaseGenerator(synthetic_app_model).generate_test_cases()[:2]
    runner = TestRunner(synthetic_app_model, driver=MockAppDriver("dashboard"), evidence_dir=tmp_path / "perf", output_base_dir=tmp_path, mock_mode=True)
    results = runner.run_suite(cases)
    assert all("duration_sec" in r and r["duration_sec"] >= 0.0 for r in results)
