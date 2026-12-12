"""Generates Excel and Markdown Execution/Defect reports for the 24 Transactions (Add & List) QA suite."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
from reports.excel_hyperlink_manager import ExcelHyperlinkManager


def generate_txn_24_reports() -> Dict[str, Any]:
    cases: List[Dict[str, Any]] = json.loads((PROJECT_ROOT / "test_data/txn_24_cases.json").read_text(encoding="utf-8"))
    raw: Dict[str, Dict[str, Any]] = json.loads((PROJECT_ROOT / "reports/execution/kubyn_txn_24_raw.json").read_text(encoding="utf-8"))

    rows: List[Dict[str, Any]] = []
    for c in cases:
        res = raw.get(c["tc_id"], {})
        rows.append({
            **c,
            "device_os": res.get("device_os", "Xiaomi 220333QBI (8e1c801) / Android 13"),
            "status": res.get("status", "NOT VERIFIED"),
            "actual_result": res.get("actual_result", "Not executed"),
            "defect_id": res.get("defect_id", ""),
            "screenshot_path": res.get("screenshot_path", ""),
            "xml_path": res.get("xml_path", ""),
            "tester": res.get("tester", "Antigravity QA Agent (8e1c801)"),
            "executed_on": res.get("executed_on", "2026-12-04"),
        })

    counts = Counter(r["status"] for r in rows)
    total = len(rows)
    passed = counts.get("PASS", 0)
    failed = counts.get("FAIL", 0)
    blocked = counts.get("BLOCKED", 0)
    not_verified = counts.get("NOT VERIFIED", 0)

    json_out = PROJECT_ROOT / "reports/execution/kubyn_txn_24_results.json"
    excel_out = PROJECT_ROOT / "reports/excel/kubyn_txn_24_QA_Report.xlsx"
    md_exec_out = PROJECT_ROOT / "reports/execution/kubyn_txn_24_EXECUTION_REPORT.md"
    md_def_out = PROJECT_ROOT / "reports/defects/kubyn_txn_24_DEFECT_REPORT.md"

    for p in (json_out, excel_out, md_exec_out, md_def_out):
        p.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    # Excel Workbook matching user's exact spreadsheet schema
    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "Executive Summary"
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    pass_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    fail_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    blk_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

    for idx, sr in enumerate([
        ["Kubyn Transactions (Add & List) 24-Case QA Report", ""],
        ["Package", "com.kubynapp (versionCode=13, versionName=1.0.0)"],
        ["Device / OS", "Xiaomi 220333QBI (8e1c801) / Android 13 (API 33)"],
        ["Executed On", "2026-12-04"],
        ["Total Test Cases", total],
        ["PASS", passed],
        ["FAIL", failed],
        ["BLOCKED", blocked],
        ["NOT VERIFIED", not_verified],
        ["Executed Pass Rate", f"{round((passed / max(1, passed + failed)) * 100, 2)}% ({passed}/{passed + failed})"],
    ], 1):
        ws_sum.append(sr)
        if idx == 1:
            ws_sum[f"A{idx}"].font = Font(bold=True, size=14, color="1F4E79")
    ws_sum.column_dimensions["A"].width = 36
    ws_sum.column_dimensions["B"].width = 60

    ws = wb.create_sheet("Transactions 24 Test Cases")
    cols = [
        "Test ID", "Module", "Type", "Test Type", "Scenario", "Steps (UI)",
        "Expected Result", "Priority", "Device / OS", "Status", "Actual Result",
        "Defect ID / Screenshot", "Tester", "Executed On",
    ]
    ws.append(cols)
    for col_idx in range(1, len(cols) + 1):
        c = ws.cell(1, col_idx)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r in rows:
        def_ev = " | ".join(x for x in (r["defect_id"], r["screenshot_path"], r["xml_path"]) if x)
        ws.append([
            r["tc_id"], r["module"], r["type"], r["test_type"], r["scenario"], r["steps"],
            r["expected"], r["priority"], r["device_os"], r["status"], r["actual_result"],
            def_ev, r["tester"], r["executed_on"],
        ])
        cur = ws.max_row
        for c_idx in range(1, len(cols) + 1):
            ws.cell(cur, c_idx).alignment = Alignment(vertical="top", wrap_text=True)
        st_cell = ws.cell(cur, 10)
        if r["status"] == "PASS":
            st_cell.fill = pass_fill
            st_cell.font = Font(bold=True, color="274E13")
        elif r["status"] == "FAIL":
            st_cell.fill = fail_fill
            st_cell.font = Font(bold=True, color="9C0006")
        else:
            st_cell.fill = blk_fill
            st_cell.font = Font(bold=True, color="7F6000")

    for idx, w in enumerate([12, 10, 10, 20, 32, 34, 42, 10, 28, 12, 54, 46, 26, 14], 1):
        ws.column_dimensions[get_column_letter(idx)].width = w
    ws.freeze_panes = "B2"

    failed_rows = [r for r in rows if r["status"] == "FAIL"]
    ws_def = wb.create_sheet("Defects Log")
    dcols = ["Defect ID", "Test ID", "Module", "Priority", "Scenario", "Actual Behavior", "Expected Behavior", "Evidence (PNG / XML)"]
    ws_def.append(dcols)
    for col_idx in range(1, len(dcols) + 1):
        c = ws_def.cell(1, col_idx)
        c.fill = header_fill
        c.font = header_font
    for r in failed_rows:
        ws_def.append([
            r["defect_id"] or f"BUG-{r['tc_id']}",
            r["tc_id"], r["module"], r["priority"], r["scenario"], r["actual_result"], r["expected"],
            f"{r['screenshot_path']} | {r['xml_path']}",
        ])
        for c_idx in range(1, len(dcols) + 1):
            ws_def.cell(ws_def.max_row, c_idx).alignment = Alignment(vertical="top", wrap_text=True)
    for idx, w in enumerate([16, 12, 10, 10, 30, 52, 42, 46], 1):
        ws_def.column_dimensions[get_column_letter(idx)].width = w

    ExcelHyperlinkManager.save_workbook(wb, excel_out, base_dirs=[PROJECT_ROOT])

    # Markdown Execution & Defect Reports
    md_lines = [
        "# Kubyn Transactions (Add & List) — 24-Case QA Execution Report",
        "",
        f"- **Package:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)",
        f"- **Device / OS:** `Xiaomi 220333QBI (8e1c801) / Android 13`",
        f"- **Executed On:** `2026-12-04` | **Total:** `{total}` | **PASS:** `{passed}` | **FAIL:** `{failed}` | **BLOCKED:** `{blocked}` | **NOT VERIFIED:** `{not_verified}`",
        "",
        "| Test ID | Module | Type | Scenario | Priority | Status | Defect ID | Actual Result | Evidence |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        act = r["actual_result"].replace("|", "\\|")
        ev_link = f"[PNG]({r['screenshot_path']})" if r["screenshot_path"] else "-"
        md_lines.append(
            f"| {r['tc_id']} | {r['module']} | {r['type']} | {r['scenario']} | {r['priority']} | **{r['status']}** | {r['defect_id'] or '-'} | {act} | {ev_link} |"
        )
    md_exec_out.write_text("\n".join(md_lines), encoding="utf-8")

    def_lines = [
        "# Kubyn Transactions (Add & List) — Defect Report",
        "",
        f"Total Defects Logged: **{len(failed_rows)}**",
        "",
    ]
    for r in failed_rows:
        def_lines += [
            f"## {r['defect_id'] or r['tc_id']}: {r['tc_id']} — {r['scenario']} ({r['priority']})",
            f"- **Module:** {r['module']}",
            f"- **Actual Behavior:** {r['actual_result']}",
            f"- **Expected Behavior:** {r['expected']}",
            f"- **Evidence:** `{r['screenshot_path']}`, `{r['xml_path']}`",
            "",
        ]
    md_def_out.write_text("\n".join(def_lines), encoding="utf-8")

    return {"total": total, "passed": passed, "failed": failed, "blocked": blocked, "not_verified": not_verified}


if __name__ == "__main__":
    print(json.dumps(generate_txn_24_reports(), indent=2))
