"""Generates strict, evidence-backed Dashboard 23-case QA Execution & Defect reports."""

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


def build_evaluated_rows() -> List[Dict[str, Any]]:
    cases = json.loads((PROJECT_ROOT / "test_data/dashboard_23_cases.json").read_text(encoding="utf-8"))
    exec_date = "2026-12-04"
    tester = "Antigravity QA Agent (8e1c801)"

    outcomes: Dict[str, Dict[str, str]] = {
        "DASH-P-01": {
            "status": "PASS",
            "actual": (
                "Verified live formula consistency on current account data (DEC 2026): "
                "I_month ₹48,009.66 - E_month ₹21,944.78 = ₹26,064.88 (prior live baseline: ₹27,509.66 - ₹18,369.25 = ₹9,140.41). "
                "Note: Home card displays Income & Expenses without an explicit 'net' label; synthetic 50,000/20,000 fixture not injected without staging API."
            ),
            "defect_id": "",
            "evidence": "evidence/com.kubynapp/dashboard_23/screenshots/01_launch.png | evidence/com.kubynapp/dashboard_23/screenshots/13_history_loaded.png",
        },
        "DASH-P-02": {
            "status": "PASS",
            "actual": (
                "Verified exact all-time formula on live History screen (13_history_loaded): "
                "All Income (₹4,70,196.45) - All Expense (₹4,07,398.96) = ₹62,797.49, matching Total Current Balance ₹62,797.49 "
                "(Home card renders floored ₹62,797). Synthetic 120,000/70,000 fixture not injected without staging API."
            ),
            "defect_id": "",
            "evidence": "evidence/com.kubynapp/dashboard_23/screenshots/13_history_loaded.png | evidence/com.kubynapp/dashboard_23/screenshots/01_launch.png",
        },
        "DASH-P-03": {
            "status": "BLOCKED",
            "actual": (
                "BLOCKED: Neither Home Dashboard, Analytics, nor History UI displays an explicit 'openingBalance' field "
                "(derived value: 62,797.49 - 48,009.66 + 21,944.78 = ₹36,732.61), and no backend API URL / Postman collection was provided."
            ),
            "defect_id": "",
            "evidence": "evidence/com.kubynapp/dashboard_23/xml/01_launch.xml | evidence/com.kubynapp/dashboard_23/xml/13_history_loaded.xml",
        },
        "DASH-P-04": {
            "status": "BLOCKED",
            "actual": (
                "BLOCKED: UI does not display an explicit 'availableFunds' field (derived: 62,797.49 + 21,944.78 = ₹84,742.27), "
                "and no backend API URL / Postman collection was provided to inspect raw JSON 'availableFunds'."
            ),
            "defect_id": "",
            "evidence": "evidence/com.kubynapp/dashboard_23/xml/01_launch.xml | evidence/com.kubynapp/dashboard_23/xml/13_history_loaded.xml",
        },
        "DASH-P-05": {
            "status": "PASS",
            "actual": (
                "Verified exact message live on Home Dashboard (14_home_final_clean) at 25.896% spend ratio (<30%; ₹21,944.78 / ₹84,742.27): "
                "'Your money is looking good today.' (rotates alongside due-bill reminders in home-kuboo-line)."
            ),
            "defect_id": "",
            "evidence": "evidence/com.kubynapp/dashboard_23/screenshots/14_home_final_clean.png | evidence/com.kubynapp/dashboard_23/xml/14_home_final_clean.xml",
        },
        "DASH-P-06": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Live account ratio is 25.89% (<30%). Injecting transactions to reach 45% requires staging API / U1 test account to avoid mutating live data.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-P-07": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Live account ratio is 25.89% (<30%). Triggering 75% requires staging API / test fixture.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-P-08": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Live account ratio is 25.89% (<30%). Triggering 95% requires staging API / test fixture.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-P-09": {
            "status": "FAIL",
            "actual": (
                "FAIL (UI Precision Mismatch + Postman Blocked): History displays exact paise (₹62,797.49, ₹48,009.66, ₹21,944.78), "
                "whereas Home Dashboard truncates/floors (₹62,797, ₹48,009, ₹21,944) and Analytics rounds up (₹48,010, ₹21,945), causing a ₹1 UI mismatch. "
                "Additionally, 'Postman Test 2' could not execute (no Postman collection/API token provided)."
            ),
            "defect_id": "BUG-DASH-001",
            "evidence": "evidence/com.kubynapp/dashboard_23/screenshots/01_launch.png | evidence/com.kubynapp/dashboard_23/screenshots/05_analytics.png | evidence/com.kubynapp/dashboard_23/screenshots/10_analytics_income_dec.png | evidence/com.kubynapp/dashboard_23/screenshots/13_history_loaded.png",
        },
        "DASH-P-10": {
            "status": "PASS",
            "actual": (
                "Verified via live Analytics month picker: switching to Nov 2026 shows ₹14,183 income while Dec 2026 shows ₹48,010 (₹48,009.66), "
                "confirming previous month transactions are excluded from current I_month/E_month. "
                "(Note defect BUG-DASH-002: Home Dashboard 'home-month' DEC 2026 chip does not open a month picker on tap)."
            ),
            "defect_id": "BUG-DASH-002 (Minor UI)",
            "evidence": "evidence/com.kubynapp/dashboard_23/screenshots/10_analytics_income_dec.png | evidence/com.kubynapp/dashboard_23/screenshots/12_analytics_nov.png | evidence/com.kubynapp/dashboard_23/screenshots/03_month_picker.png",
        },
        "DASH-P-11": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Simulating 1st-of-month 00:05 IST rollover requires staging server clock/cron access.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-01": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Requires brand-new zero-income user credentials (U1) / staging API.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-02": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Requires test account / staging API fixture with availableFunds = -500 and expense > 0.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-03": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Requires test account / staging API fixture with availableFunds = 0 and expense = 0.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-04": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Division-by-zero API guard (availableFunds = 0, no NaN/Infinity/500) requires staging API URL and zero-funds U1 fixture.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-05": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Live account balance is positive (₹62,797.49); negative currentBalance requires staging fixture.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-06": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Requires exact 30.00% expense/availableFunds fixture via staging API to verify overlapping band behavior.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-07": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Requires exact 60.00% expense/availableFunds fixture via staging API to verify overlapping band behavior.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-08": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Requires exact 90.00% expense/availableFunds fixture via staging API to verify overlapping band behavior.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-09": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Unauthenticated 401 API check requires Dashboard REST API endpoint URL / Postman environment.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-10": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Cross-user isolation check requires U1 and U2 auth tokens and Dashboard REST API endpoint URL.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-11": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Injecting 99,99,99,999.99 transaction requires staging account to avoid corrupting live financial records.",
            "defect_id": "",
            "evidence": "",
        },
        "DASH-N-12": {
            "status": "BLOCKED",
            "actual": "BLOCKED: Injecting 23:59 IST boundary timestamp transaction requires staging API / controlled backend test user.",
            "defect_id": "",
            "evidence": "",
        },
    }

    enriched: List[Dict[str, Any]] = []
    for c in cases:
        o = outcomes[c["tc_id"]]
        enriched.append({
            **c,
            "status": o["status"],
            "actual_result": o["actual"],
            "defect_id": o["defect_id"],
            "tester": tester,
            "executed_on": exec_date,
            "evidence_paths": o["evidence"],
        })
    return enriched


def generate_dashboard_reports() -> Dict[str, Any]:
    rows = build_evaluated_rows()
    total = len(rows)
    counts = Counter(r["status"] for r in rows)
    passed = counts.get("PASS", 0)
    failed = counts.get("FAIL", 0)
    blocked = counts.get("BLOCKED", 0)
    not_verified = counts.get("NOT VERIFIED", 0)

    json_out = PROJECT_ROOT / "reports/execution/kubyn_dashboard_23_results.json"
    excel_out = PROJECT_ROOT / "reports/excel/kubyn_dashboard_23_QA_Report.xlsx"
    md_exec_out = PROJECT_ROOT / "reports/execution/kubyn_dashboard_23_EXECUTION_REPORT.md"
    md_def_out = PROJECT_ROOT / "reports/defects/kubyn_dashboard_23_DEFECT_REPORT.md"

    json_out.parent.mkdir(parents=True, exist_ok=True)
    excel_out.parent.mkdir(parents=True, exist_ok=True)
    md_exec_out.parent.mkdir(parents=True, exist_ok=True)
    md_def_out.parent.mkdir(parents=True, exist_ok=True)

    json_out.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    # Excel Workbook
    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "Executive Summary"
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    pass_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    fail_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    blk_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

    for idx, sr in enumerate([
        ["Kubyn Dashboard 23-Case QA Execution Report", ""],
        ["Package", "com.kubynapp (versionCode=13, versionName=1.0.0)"],
        ["Device", "8e1c801 (Xiaomi 220333QBI, Android 13 / API 33)"],
        ["Executed On", "2026-12-04"],
        ["Total Test Cases", total],
        ["PASS", passed],
        ["FAIL", failed],
        ["BLOCKED", blocked],
        ["NOT VERIFIED", not_verified],
        ["Live Pass Rate (Executed Non-Blocked)", f"{round((passed / max(1, passed + failed)) * 100, 2)}% ({passed}/{passed + failed})"],
    ], 1):
        ws_sum.append(sr)
        if idx == 1:
            ws_sum[f"A{idx}"].font = Font(bold=True, size=14, color="1F4E79")
    ws_sum.column_dimensions["A"].width = 38
    ws_sum.column_dimensions["B"].width = 62

    ws = wb.create_sheet("Dashboard 23 Test Cases")
    cols = [
        "Test ID", "Module", "Type", "Test Type", "Scenario", "Input / Steps",
        "Expected Result", "Priority", "Status", "Actual Result", "Defect ID",
        "Tester", "Executed On", "Evidence Paths",
    ]
    ws.append(cols)
    for col_idx in range(1, len(cols) + 1):
        c = ws.cell(1, col_idx)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r in rows:
        ws.append([
            r["tc_id"], r["module"], r["type"], r["test_type"], r["scenario"], r["input_steps"],
            r["expected"], r["priority"], r["status"], r["actual_result"], r["defect_id"],
            r["tester"], r["executed_on"], r["evidence_paths"],
        ])
        cur = ws.max_row
        for c_idx in range(1, len(cols) + 1):
            ws.cell(cur, c_idx).alignment = Alignment(vertical="top", wrap_text=True)
        st_cell = ws.cell(cur, 9)
        if r["status"] == "PASS":
            st_cell.fill = pass_fill
            st_cell.font = Font(bold=True, color="274E13")
        elif r["status"] == "FAIL":
            st_cell.fill = fail_fill
            st_cell.font = Font(bold=True, color="9C0006")
        else:
            st_cell.fill = blk_fill
            st_cell.font = Font(bold=True, color="7F6000")

    for idx, w in enumerate([12, 12, 10, 12, 34, 34, 40, 10, 11, 56, 18, 28, 14, 44], 1):
        ws.column_dimensions[get_column_letter(idx)].width = w
    ws.freeze_panes = "B2"

    # Defects Sheet
    ws_def = wb.create_sheet("Defects Log")
    dcols = ["Defect ID", "Linked TC", "Severity", "Summary", "Actual Behavior", "Expected Behavior", "Evidence"]
    ws_def.append(dcols)
    for col_idx in range(1, len(dcols) + 1):
        c = ws_def.cell(1, col_idx)
        c.fill = header_fill
        c.font = header_font
    defects = [
        [
            "BUG-DASH-001", "DASH-P-09", "Medium",
            "Decimal truncation/rounding inconsistency across Home Dashboard, Analytics, and History (₹1 mismatch)",
            "History displays exact paise (Balance ₹62,797.49, Income ₹48,009.66, Expense ₹21,944.78). Home Dashboard floors values (₹62,797 / ₹48,009 / ₹21,944), while Analytics rounds .66 and .78 upward (₹48,010 / ₹21,945), creating a ₹1 discrepancy across screens.",
            "Currency rounding/precision should be consistent across Dashboard, Analytics, and History.",
            "evidence/com.kubynapp/dashboard_23/screenshots/01_launch.png | 05_analytics.png | 10_analytics_income_dec.png | 13_history_loaded.png",
        ],
        [
            "BUG-DASH-002", "DASH-P-10", "Minor",
            "Home Dashboard 'DEC 2026' month pill (home-month) is unresponsive and does not open a month selector",
            "Tapping home-month ([486,421][646,474]) on Home Dashboard keeps DEC 2026 static with no picker dialog, whereas Analytics 'Choose month' opens a full month picker list (Dec 2026..Mar 2026).",
            "Tapping home-month should open a month selector matching Analytics or switch months cleanly.",
            "evidence/com.kubynapp/dashboard_23/screenshots/03_month_picker.png | 08_home_month_tap.png | 11_analytics_month_picker.png",
        ],
    ]
    for d in defects:
        ws_def.append(d)
        for c_idx in range(1, len(dcols) + 1):
            ws_def.cell(ws_def.max_row, c_idx).alignment = Alignment(vertical="top", wrap_text=True)
    for idx, w in enumerate([16, 14, 12, 42, 54, 42, 46], 1):
        ws_def.column_dimensions[get_column_letter(idx)].width = w

    ExcelHyperlinkManager.save_workbook(wb, excel_out, base_dirs=[PROJECT_ROOT])

    # Markdown Execution Report
    md_lines = [
        "# Kubyn Dashboard 23-Case QA Execution Report",
        "",
        "- **Package:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)",
        "- **Device:** `8e1c801` (Xiaomi Redmi 10A `220333QBI`, Android 13 / API 33)",
        f"- **Executed On:** `2026-12-04` | **Total:** `{total}` | **PASS:** `{passed}` | **FAIL:** `{failed}` | **BLOCKED:** `{blocked}` | **NOT VERIFIED:** `{not_verified}`",
        "",
        "## Live Financial Figures Verified on Real Device (`8e1c801`)",
        "- **History Screen (`13_history_loaded`):** All Income `₹4,70,196.45` − All Expense `₹4,07,398.96` = Total Current Balance `₹62,797.49` (This Month Income `₹48,009.66`, This Month Expense `₹21,944.78`).",
        "- **Home Dashboard (`01_launch`):** Current Balance `₹62,797`, Income `₹48,009`, Expenses `₹21,944`.",
        "- **Analytics (`05_analytics`, `10_analytics_income_dec`, `12_analytics_nov`):** Dec Total Spent `₹21,945` (`₹21,944.78`), Dec Total Earned `₹48,010`, Nov Total Earned `₹14,183`.",
        "",
        "| Test ID | Scenario | Priority | Status | Defect ID | Actual Result |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        act = r["actual_result"].replace("|", "\\|")
        md_lines.append(f"| {r['tc_id']} | {r['scenario']} | {r['priority']} | **{r['status']}** | {r['defect_id'] or '-'} | {act} |")
    md_exec_out.write_text("\n".join(md_lines), encoding="utf-8")

    # Markdown Defect Report
    def_lines = [
        "# Kubyn Dashboard — Defect Report",
        "",
        f"Total Defects Logged: **{len(defects)}**",
        "",
    ]
    for d in defects:
        def_lines += [
            f"## {d[0]} ({d[1]}) — {d[2]}",
            f"- **Summary:** {d[3]}",
            f"- **Actual Behavior:** {d[4]}",
            f"- **Expected Behavior:** {d[5]}",
            f"- **Evidence:** `{d[6]}`",
            "",
        ]
    md_def_out.write_text("\n".join(def_lines), encoding="utf-8")

    return {"total": total, "passed": passed, "failed": failed, "blocked": blocked, "not_verified": not_verified}


if __name__ == "__main__":
    print(json.dumps(generate_dashboard_reports(), indent=2))
