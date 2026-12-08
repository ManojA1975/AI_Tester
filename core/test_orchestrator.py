# -*- coding: utf-8 -*-
"""
core/test_orchestrator.py
Unified end-to-end orchestrator connecting all 5 components for ANY Android package:
1. Self-Locator & App Explorer
2. Test Case Writer (Dynamic Requirement & Scenario Synthesis)
3. Testing Types
4. Test Executor (Step-by-step live or mock verification)
5. Report Generator (Multi-sheet Excel, Markdown, JSON & Defect Log)
"""

import json
import re
import time
from pathlib import Path
from typing import Optional, Dict, Any, List

from .app_explorer import AppExplorer
from .ai_reasoner import AIReasoner
from .device_manager import DeviceManager
from .driver_manager import DriverManager
from .input_collector import InteractiveInputCollector
from .models import AppModel


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestOrchestrator:
    __test__ = False

    def __init__(
        self,
        package_name: str,
        serial: Optional[str] = None,
        apk_path: Optional[Path] = None,
        input_collector: Optional[InteractiveInputCollector] = None,
        ai_provider: str = "auto",
        mock_driver=None,
        output_base_dir: Optional[Path] = None,
    ):
        self.package_name = package_name
        self.apk_path = apk_path
        self.device_mgr = DeviceManager(serial=serial)
        self.driver_mgr = DriverManager.get_instance()
        self.collector = input_collector or InteractiveInputCollector(interactive=True)
        self.ai = AIReasoner(provider=ai_provider)
        self.mock_driver = mock_driver
        self.output_base = output_base_dir or PROJECT_ROOT

        pkg_slug = re.sub(r"[^a-zA-Z0-9_.-]+", "_", package_name)
        self.run_id = time.strftime("run_%Y%m%d_%H%M%S")
        self.run_evidence_dir = self.output_base / "evidence" / pkg_slug / self.run_id
        self.run_evidence_dir.mkdir(parents=True, exist_ok=True)

    def run_full_pipeline(
        self,
        mode: str = "full",
        max_screens: int = 20,
        max_depth: int = 4,
        test_types_filter: Optional[List[str]] = None,
        existing_model_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """
        Executes the full universal mobile QA pipeline:
        Explore -> Generate Test Plan -> Execute -> Generate Reports.
        """
        from test_case_writer import TestCaseGenerator, ExcelWriter
        from test_executor import TestRunner
        from reports import ReportGenerator

        # Stage 1: App Discovery / Model Loading
        if existing_model_path and existing_model_path.exists():
            app_model = AppModel.from_dict(json.loads(existing_model_path.read_text(encoding="utf-8")))
        else:
            explorer = AppExplorer(
                package_name=self.package_name,
                serial=self.device_mgr.serial,
                apk_path=self.apk_path,
                driver=self.mock_driver,
                device_manager=self.device_mgr,
                input_collector=self.collector,
                ai_reasoner=self.ai,
                evidence_root=self.run_evidence_dir / "discovery",
                max_screens=max_screens,
                max_depth=max_depth,
            )
            app_model = explorer.explore(use_mock_walk=(self.mock_driver is not None))

        pkg_slug = re.sub(r"[^a-zA-Z0-9_.-]+", "_", self.package_name)
        model_out = self.output_base / "reports" / "execution" / f"{pkg_slug}_discovery_model.json"
        model_out.parent.mkdir(parents=True, exist_ok=True)
        model_out.write_text(json.dumps(app_model.to_dict(), indent=2), encoding="utf-8")

        if mode == "explore":
            return {"status": "explored", "app_model_path": str(model_out), "app_model": app_model.to_dict()}

        # Stage 2: Dynamic Test Case Generation
        writer = TestCaseGenerator(app_model=app_model, ai_reasoner=self.ai)
        test_cases = writer.generate_test_cases(test_types_filter=test_types_filter)
        plan_xlsx = self.output_base / "reports" / "excel" / f"{pkg_slug}_Test_Plan.xlsx"
        ExcelWriter.write_workbook(test_cases, plan_xlsx, app_name=app_model.app_name)

        if mode == "plan":
            return {
                "status": "planned",
                "app_model_path": str(model_out),
                "test_plan_xlsx": str(plan_xlsx),
                "total_test_cases": len(test_cases),
            }

        # Stage 3: Dynamic Test Execution
        runner = TestRunner(
            app_model=app_model,
            serial=self.device_mgr.serial,
            input_collector=self.collector,
            driver=self.mock_driver,
            evidence_dir=self.run_evidence_dir / "execution",
            output_base_dir=self.output_base,
        )
        results = runner.run_suite(test_cases)

        # Stage 4: Report Generation
        reporter = ReportGenerator(
            execution_results=results,
            app_model=app_model,
            metadata={
                "package_name": app_model.package_name,
                "app_name": app_model.app_name,
                "device": app_model.device_info,
                "date": time.strftime("%Y-%m-%d %H:%M:%S"),
                "ai_backend": self.ai.active_backend(),
                "mock_mode": self.mock_driver is not None,
            },
        )
        exec_xlsx = self.output_base / "reports" / "excel" / f"{pkg_slug}_QA_Execution_Report.xlsx"
        exec_md = self.output_base / "reports" / "execution" / f"{pkg_slug}_EXECUTION_REPORT.md"
        defect_md = self.output_base / "reports" / "defects" / f"{pkg_slug}_DEFECT_REPORT.md"
        summary_json = self.output_base / "reports" / "execution" / f"{pkg_slug}_EXECUTION_RESULTS.json"

        reporter.generate_excel_execution_report(exec_xlsx)
        reporter.generate_markdown_execution_report(exec_md)
        reporter.generate_defect_report(defect_md)
        reporter.generate_summary_report(summary_json)

        if self.mock_driver is None:
            self.driver_mgr.quit_driver()

        return {
            "status": "completed",
            "app_model_path": str(model_out),
            "test_plan_xlsx": str(plan_xlsx),
            "execution_report_xlsx": str(exec_xlsx),
            "execution_report_md": str(exec_md),
            "defect_report_md": str(defect_md),
            "execution_results_json": str(summary_json),
            "total_test_cases": len(results),
            "passed": sum(1 for r in results if r.get("status") == "PASS"),
            "failed": sum(1 for r in results if r.get("status") == "FAIL"),
            "blocked": sum(1 for r in results if r.get("status") == "BLOCKED"),
            "not_verified": sum(1 for r in results if r.get("status") == "NOT VERIFIED"),
        }
