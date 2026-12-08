# -*- coding: utf-8 -*-
"""Universal Functional Test Suite verifying dynamic discovery, test generation, and execution."""

from pathlib import Path
from test_case_writer import TestCaseGenerator, ExcelWriter
from test_executor import TestRunner
from reports import ReportGenerator
from test_types.conftest import MockAppDriver


def test_universal_discovery_discovers_screens_and_edges(synthetic_app_model):
    assert synthetic_app_model.package_name == "com.demo.universalapp"
    assert len(synthetic_app_model.screens) >= 3
    assert len(synthetic_app_model.edges) >= 2


def test_dynamic_test_case_generation_and_excel_plan(synthetic_app_model, tmp_path):
    generator = TestCaseGenerator(app_model=synthetic_app_model)
    cases = generator.generate_test_cases()
    assert len(cases) >= 5
    assert all(tc["Test Case ID"].startswith("UNIV") for tc in cases)
    out = ExcelWriter.write_workbook(cases, tmp_path / "Universal_Plan.xlsx", app_name=synthetic_app_model.app_name)
    assert out.exists() and out.stat().st_size > 1000


def test_end_to_end_execution_and_reporting(synthetic_app_model, tmp_path):
    generator = TestCaseGenerator(app_model=synthetic_app_model)
    cases = generator.generate_test_cases()
    runner = TestRunner(
        app_model=synthetic_app_model,
        driver=MockAppDriver(initial_screen="dashboard"),
        evidence_dir=tmp_path / "exec_ev",
        output_base_dir=tmp_path,
        mock_mode=True,
    )
    results = runner.run_suite(cases[:6])
    assert len(results) == 6
    statuses = {r["status"] for r in results}
    assert statuses.issubset({"PASS", "FAIL", "BLOCKED", "NOT VERIFIED", "NOT RUN"})

    reporter = ReportGenerator(results, app_model=synthetic_app_model)
    xlsx = reporter.generate_excel_execution_report(tmp_path / "exec_report.xlsx")
    md = reporter.generate_markdown_execution_report(tmp_path / "exec_report.md")
    js = reporter.generate_summary_report(tmp_path / "exec_summary.json")
    assert xlsx.exists() and md.exists() and js.exists()


def test_orchestrator_full_pipeline_end_to_end(tmp_path):
    from core.input_collector import InteractiveInputCollector
    from core.test_orchestrator import TestOrchestrator

    collector = InteractiveInputCollector(preconfigured={"mobile_number": "9998887776"}, interactive=False)
    orch = TestOrchestrator(
        package_name="com.demo.universalapp",
        input_collector=collector,
        ai_provider="local",
        mock_driver=MockAppDriver(initial_screen="auth"),
        output_base_dir=tmp_path,
    )
    summary = orch.run_full_pipeline(mode="full", max_screens=10, max_depth=3)
    assert summary["status"] == "completed"
    assert summary["total_test_cases"] >= 6
    assert Path(summary["execution_report_xlsx"]).exists()
    assert Path(summary["execution_report_md"]).exists()
    assert Path(summary["execution_results_json"]).exists()
