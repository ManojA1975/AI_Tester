# -*- coding: utf-8 -*-
"""
reports/report_generator.py
Universal Multi-Sheet Report Generator for ANY Android application.
Generates:
1. Multi-sheet Excel Execution & Coverage Report (KPIs, Module Breakdown, Cases, Defects, Coverage Matrix)
2. Markdown Execution Report
3. Markdown Defect Report
4. Machine-readable JSON Execution Summary
"""

import json
import os
from collections import defaultdict
from pathlib import Path
from typing import List, Dict, Any, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from core.models import AppModel
from execution_recovery.screenshot_annotator import ScreenshotAnnotator
from .excel_hyperlink_manager import ExcelHyperlinkManager, PROJECT_ROOT

FONT_FAMILY = "Segoe UI"
THIN_BORDER = Border(
    left=Side(style="thin", color="E5E7EB"),
    right=Side(style="thin", color="E5E7EB"),
    top=Side(style="thin", color="E5E7EB"),
    bottom=Side(style="thin", color="E5E7EB"),
)
HEADER_FILL = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
HEADER_FONT = Font(name=FONT_FAMILY, size=9, bold=True, color="FFFFFF")

STATUS_STYLES = {
    "PASS": {"fill": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"), "font": Font(name=FONT_FAMILY, size=9, bold=True, color="166534")},
    "FAIL": {"fill": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"), "font": Font(name=FONT_FAMILY, size=9, bold=True, color="991B1B")},
    "BLOCKED": {"fill": PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"), "font": Font(name=FONT_FAMILY, size=9, bold=True, color="92400E")},
    "NOT VERIFIED": {"fill": PatternFill(start_color="F3F4F6", end_color="F3F4F6", fill_type="solid"), "font": Font(name=FONT_FAMILY, size=9, bold=True, color="4B5563")},
    "NOT RUN": {"fill": PatternFill(start_color="E5E7EB", end_color="E5E7EB", fill_type="solid"), "font": Font(name=FONT_FAMILY, size=9, bold=True, color="374151")},
}


class ReportGenerator:
    def __init__(
        self,
        execution_results: List[Dict[str, Any]],
        app_model: Optional[AppModel] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.results = execution_results
        self.app_model = app_model
        self.metadata = metadata or {
            "package_name": app_model.package_name if app_model else "unknown.package",
            "app_name": app_model.app_name if app_model else "Android App",
            "device": app_model.device_info if app_model else {},
            "date": "N/A",
            "ai_backend": "local_semantic",
            "mock_mode": False,
        }

    def _compute_metrics(self) -> Dict[str, Any]:
        tot = len(self.results)
        pass_cnt = sum(1 for r in self.results if r.get("status") == "PASS")
        fail_cnt = sum(1 for r in self.results if r.get("status") == "FAIL")
        blocked_cnt = sum(1 for r in self.results if r.get("status") == "BLOCKED")
        nv_cnt = sum(1 for r in self.results if r.get("status") == "NOT VERIFIED")
        nr_cnt = sum(1 for r in self.results if r.get("status") == "NOT RUN")
        evaluated = pass_cnt + fail_cnt
        pass_rate = (pass_cnt / evaluated * 100) if evaluated > 0 else 0.0

        discovered_screens = len(self.app_model.screens) if self.app_model else 0
        verified_screens = len({r.get("screen_id") for r in self.results if r.get("status") == "PASS" and r.get("screen_id")})
        screen_cov = (verified_screens / discovered_screens * 100) if discovered_screens > 0 else 0.0

        return {
            "total_test_cases": tot,
            "passed": pass_cnt,
            "failed": fail_cnt,
            "blocked": blocked_cnt,
            "not_verified": nv_cnt,
            "not_run": nr_cnt,
            "evaluated_pass_rate_percent": round(pass_rate, 2),
            "discovered_screens": discovered_screens,
            "functionally_verified_screens": verified_screens,
            "screen_verification_coverage_percent": round(screen_cov, 2),
        }

    @staticmethod
    def _style_header(ws, row: int, headers: List[str], fill=HEADER_FILL) -> None:
        for c_idx, h in enumerate(headers, 1):
            c = ws.cell(row=row, column=c_idx, value=h)
            c.fill = fill
            c.font = HEADER_FONT
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = THIN_BORDER

    @staticmethod
    def _autofit(ws) -> None:
        for col in ws.columns:
            max_len = max((len(str(cell.value or "").splitlines()[0]) if cell.value else 0) for cell in col[:40])
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 45)

    def _populate_cases_sheet(self, ws, cases: List[Dict[str, Any]]) -> None:
        hdrs = [
            "Test Case ID", "Module", "Test Type", "Screen ID", "Priority", "Scenario",
            "Status", "Expected Result", "Actual Result", "Evidence Path", "XML Path", "Defect ID", "Blocked Reason", "Remarks",
        ]
        self._style_header(ws, 1, hdrs)
        for r_idx, r in enumerate(cases, 2):
            vals = [
                r.get("test_case_id"), r.get("module"), r.get("test_type"), r.get("screen_id"),
                r.get("priority"), r.get("scenario"), r.get("status"), r.get("expected"),
                r.get("actual_result"), r.get("evidence_path"), r.get("xml_path"),
                r.get("defect_id"), r.get("blocked_reason"), r.get("remarks"),
            ]
            for c_idx, v in enumerate(vals, 1):
                cell = ws.cell(row=r_idx, column=c_idx, value=v)
                cell.font = Font(name=FONT_FAMILY, size=9)
                cell.border = THIN_BORDER
                cell.alignment = Alignment(vertical="top", wrap_text=True)
            st = r.get("status", "NOT VERIFIED")
            st_cell = ws.cell(row=r_idx, column=7)
            st_style = STATUS_STYLES.get(st, STATUS_STYLES["NOT VERIFIED"])
            st_cell.fill = st_style["fill"]
            st_cell.font = st_style["font"]
            st_cell.alignment = Alignment(horizontal="center", vertical="center")
        self._autofit(ws)

    def _prepare_annotated_evidence(self, output_path: Path) -> None:
        inferred_base = (
            output_path.parent.parent.parent
            if output_path.parent.name in ("excel", "execution", "defects") and output_path.parent.parent.name == "reports"
            else PROJECT_ROOT
        )
        ScreenshotAnnotator.prepare_results(self.results, base_dir=inferred_base)
        if os.environ.get("KUBYN_ONEDRIVE_AUTO_UPLOAD", "1") != "0":
            try:
                from .cloud_evidence_manager import CloudEvidenceManager, OneDriveGraphClient

                recipients_env = os.environ.get("KUBYN_ONEDRIVE_RECIPIENTS", "").strip()
                client = OneDriveGraphClient()
                if client.has_token and recipients_env:
                    cloud_mgr = CloudEvidenceManager(
                        project_root=inferred_base,
                        client=client,
                        recipients=recipients_env,
                    )
                    for row in self.results:
                        for key in ("evidence_path", "xml_path"):
                            raw_p = str(row.get(key) or "").strip()
                            if not raw_p:
                                continue
                            cand = Path(raw_p)
                            if not cand.is_absolute():
                                cand = (inferred_base / cand).resolve()
                            if cand.is_file():
                                cloud_mgr.upload_and_share_file(cand)
            except Exception:
                # Never abort local report generation if cloud auth/recipients/policy is unavailable
                pass

    def generate_excel_execution_report(self, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._prepare_annotated_evidence(output_path)
        wb = openpyxl.Workbook()
        metrics = self._compute_metrics()
        app_name = str(self.metadata.get("app_name", "ANDROID APP")).upper()
        pkg = self.metadata.get("package_name", "")

        # Sheet 1: Execution Summary
        ws_sum = wb.active
        ws_sum.title = "Execution Summary"
        ws_sum["A1"] = f"{app_name} ({pkg}) — UNIVERSAL AI MOBILE QA EXECUTION REPORT"
        ws_sum["A1"].font = Font(name=FONT_FAMILY, size=13, bold=True, color="1B365D")
        dev = self.metadata.get("device", {})
        dev_str = f"{dev.get('manufacturer', '')} {dev.get('model', 'Device')} (Serial: {dev.get('serial', 'N/A')}, Android {dev.get('android_version', 'N/A')})"
        ws_sum["A2"] = f"Device: {dev_str} | AI Backend: {self.metadata.get('ai_backend')} | Mode: {'MOCK' if self.metadata.get('mock_mode') else 'REAL DEVICE'} | Date: {self.metadata.get('date')}"
        ws_sum["A2"].font = Font(name=FONT_FAMILY, size=9, italic=True, color="4B5563")

        kpis = [
            ("TOTAL CASES", metrics["total_test_cases"]),
            ("PASSED", metrics["passed"]),
            ("FAILED", metrics["failed"]),
            ("BLOCKED", metrics["blocked"]),
            ("NOT VERIFIED", metrics["not_verified"]),
            ("EVALUATED PASS RATE", f"{metrics['evaluated_pass_rate_percent']:.1f}%"),
            ("SCREEN COVERAGE", f"{metrics['screen_verification_coverage_percent']:.1f}%"),
        ]
        for idx, (label, val) in enumerate(kpis, 1):
            c_hdr = ws_sum.cell(row=4, column=idx, value=label)
            c_hdr.fill = HEADER_FILL
            c_hdr.font = HEADER_FONT
            c_hdr.alignment = Alignment(horizontal="center", vertical="center")
            c_val = ws_sum.cell(row=5, column=idx, value=val)
            c_val.font = Font(name=FONT_FAMILY, size=11, bold=True, color="111827")
            c_val.alignment = Alignment(horizontal="center", vertical="center")
            c_val.border = THIN_BORDER

        ws_sum["A7"] = "MODULE-WISE EXECUTION BREAKDOWN"
        ws_sum["A7"].font = Font(name=FONT_FAMILY, size=10, bold=True, color="1B365D")
        self._style_header(ws_sum, 8, ["Module Name", "Total", "PASS", "FAIL", "BLOCKED", "NOT VERIFIED", "Pass Rate (%)"])

        mod_groups = defaultdict(list)
        for r in self.results:
            mod_groups[r.get("module", "General")].append(r)

        for row_i, m_name in enumerate(sorted(mod_groups.keys()), 9):
            m_list = mod_groups[m_name]
            mp = sum(1 for c in m_list if c.get("status") == "PASS")
            mf = sum(1 for c in m_list if c.get("status") == "FAIL")
            mb = sum(1 for c in m_list if c.get("status") == "BLOCKED")
            mnv = sum(1 for c in m_list if c.get("status") == "NOT VERIFIED")
            rate = (mp / (mp + mf) * 100) if (mp + mf) > 0 else 0.0
            for c_i, val in enumerate([m_name, len(m_list), mp, mf, mb, mnv, f"{rate:.1f}%"], 1):
                cell = ws_sum.cell(row=row_i, column=c_i, value=val)
                cell.border = THIN_BORDER
        self._autofit(ws_sum)

        # Sheet 2: All Executed Cases
        self._populate_cases_sheet(wb.create_sheet("Executed Cases"), self.results)

        # Sheet 3: Defect Mapping
        ws_def = wb.create_sheet("Defect Report")
        def_hdrs = ["Defect ID", "Test Case ID", "Module", "Screen ID", "Expected Result", "Actual Result", "Evidence Path"]
        self._style_header(ws_def, 1, def_hdrs, fill=PatternFill(start_color="991B1B", end_color="991B1B", fill_type="solid"))
        failures = [r for r in self.results if r.get("status") == "FAIL"]
        for r_idx, d in enumerate(failures, 2):
            for c_idx, v in enumerate(
                [d.get("defect_id"), d.get("test_case_id"), d.get("module"), d.get("screen_id"), d.get("expected"), d.get("actual_result"), d.get("evidence_path")],
                1,
            ):
                c = ws_def.cell(row=r_idx, column=c_idx, value=v)
                c.border = THIN_BORDER
        self._autofit(ws_def)

        # Sheet 4: Screen Coverage Matrix (Visit vs Functional Verification)
        if self.app_model:
            ws_cov = wb.create_sheet("Coverage Matrix")
            self._style_header(ws_cov, 1, ["Screen ID", "Screen Name", "Module", "Role", "Elements", "Interactive", "Visit Evidence", "Functional Status"])
            for r_idx, s in enumerate(self.app_model.screens.values(), 2):
                scr_res = [r.get("status") for r in self.results if r.get("screen_id") == s.screen_id]
                if "FAIL" in scr_res:
                    func_st = "FAILED"
                elif "PASS" in scr_res:
                    func_st = "FUNCTIONALLY_VERIFIED"
                elif scr_res:
                    func_st = scr_res[0]
                else:
                    func_st = "VISITED_ONLY"
                for c_idx, v in enumerate(
                    [s.screen_id, s.screen_name, s.module, s.screen_role, s.element_count, s.interactive_count, s.screenshot_path, func_st],
                    1,
                ):
                    c = ws_cov.cell(row=r_idx, column=c_idx, value=v)
                    c.border = THIN_BORDER
            self._autofit(ws_cov)

        ExcelHyperlinkManager.save_workbook(wb, output_path, base_dirs=[PROJECT_ROOT])
        return output_path

    def generate_defect_report(self, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._prepare_annotated_evidence(output_path)
        defects = [r for r in self.results if r.get("status") == "FAIL"]
        app_name = self.metadata.get("app_name", "Android App")
        pkg = self.metadata.get("package_name", "")

        lines = [
            f"# {app_name} (`{pkg}`) — AUTOMATED DEFECT REPORT",
            "",
            f"**Execution Date:** {self.metadata.get('date')}  ",
            f"**Total Confirmed Defects:** **{len(defects)}**  ",
            "",
            "---",
            "",
        ]
        if not defects:
            lines.append("No functional defects logged during this execution run.")
        else:
            for idx, d in enumerate(defects, 1):
                lines.extend([
                    f"### {idx}. [{d.get('defect_id')}] {d.get('test_case_id')} ({d.get('module')})",
                    f"- **Screen:** `{d.get('screen_id')}`",
                    f"- **Scenario:** {d.get('scenario')}",
                    f"- **Expected:** {d.get('expected')}",
                    f"- **Actual:** {d.get('actual_result')}",
                    f"- **Evidence:** `{d.get('evidence_path')}`",
                    "",
                ])
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def generate_markdown_execution_report(self, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        m = self._compute_metrics()
        app_name = self.metadata.get("app_name", "Android App")
        pkg = self.metadata.get("package_name", "")
        lines = [
            f"# {app_name} (`{pkg}`) — UNIVERSAL AI MOBILE QA EXECUTION REPORT",
            "",
            f"- **Date:** {self.metadata.get('date')}",
            f"- **Execution Mode:** {'Offline Mock Verification' if self.metadata.get('mock_mode') else 'Real Physical Device'}",
            f"- **AI Backend:** `{self.metadata.get('ai_backend')}`",
            "",
            "## Summary Metrics",
            "",
            "| Metric | Value |",
            "|:---|---:|",
            f"| Total Executed | {m['total_test_cases']} |",
            f"| PASS | {m['passed']} |",
            f"| FAIL | {m['failed']} |",
            f"| BLOCKED | {m['blocked']} |",
            f"| NOT VERIFIED | {m['not_verified']} |",
            f"| Evaluated Pass Rate | {m['evaluated_pass_rate_percent']:.1f}% |",
            f"| Discovered Screens | {m['discovered_screens']} |",
            f"| Functionally Verified Screens | {m['functionally_verified_screens']} ({m['screen_verification_coverage_percent']:.1f}%) |",
            "",
        ]
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def generate_summary_report(self, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        summary_data = {
            "metadata": self.metadata,
            "metrics": self._compute_metrics(),
            "results": self.results,
        }
        output_path.write_text(json.dumps(summary_data, indent=2), encoding="utf-8")
        return output_path
