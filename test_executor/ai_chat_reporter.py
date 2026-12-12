"""Generates Excel, Markdown Execution, and Markdown Defect reports for Kubyn 183 AI Chat Intent Suite."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
from reports.excel_hyperlink_manager import ExcelHyperlinkManager


def generate_ai_chat_reports(
    raw_json_path: Path,
    excel_out_path: Path,
    exec_md_path: Path,
    defect_md_path: Path,
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = json.loads(raw_json_path.read_text(encoding="utf-8"))
    total = len(rows)
    counts = Counter(r.get("status", "NOT VERIFIED") for r in rows)
    passed = counts.get("PASS", 0)
    failed = counts.get("FAIL", 0)
    blocked = counts.get("BLOCKED", 0)
    not_verified = counts.get("NOT VERIFIED", 0)
    latencies = [float(r.get("latency_sec", 0.0) or 0.0) for r in rows if r.get("latency_sec")]
    avg_latency = round(sum(latencies) / max(1, len(latencies)), 2)

    # ---- 1. Excel Workbook ----
    excel_out_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "Executive Summary"

    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    pass_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    fail_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    blk_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

    summary_rows = [
        ["Kubyn AI Chat (Kuboo) - 183 Intent QA Execution Report", ""],
        ["Package", "com.kubynapp (versionCode=13, versionName=1.0.0)"],
        ["Device", "8e1c801 (Xiaomi 220333QBI, Android 13 / API 33)"],
        ["Total Test Cases Executed", total],
        ["PASS", passed],
        ["FAIL", failed],
        ["BLOCKED", blocked],
        ["NOT VERIFIED", not_verified],
        ["Pass Rate (%)", round((passed / max(1, total)) * 100, 2)],
        ["Average Turnaround Latency (s)", avg_latency],
    ]
    for idx, sr in enumerate(summary_rows, 1):
        ws_sum.append(sr)
        if idx == 1:
            ws_sum[f"A{idx}"].font = Font(bold=True, size=14, color="1F4E79")
    ws_sum.column_dimensions["A"].width = 36
    ws_sum.column_dimensions["B"].width = 58

    # Category / Sub-Category Breakdown on Summary
    ws_sum.append([])
    ws_sum.append(["Category", "Sub-Category", "Total", "PASS", "FAIL", "Pass Rate (%)"])
    hdr_row = ws_sum.max_row
    for col in range(1, 7):
        cell = ws_sum.cell(hdr_row, col)
        cell.fill = header_fill
        cell.font = header_font

    sub_order: List[tuple] = []
    for r in rows:
        key = (r.get("category", ""), r.get("sub_category", ""))
        if key not in sub_order:
            sub_order.append(key)
    for cat, sub in sub_order:
        sub_rows = [r for r in rows if r.get("category") == cat and r.get("sub_category") == sub]
        sp = sum(1 for r in sub_rows if r.get("status") == "PASS")
        sf = sum(1 for r in sub_rows if r.get("status") == "FAIL")
        st = len(sub_rows)
        ws_sum.append([cat, sub, st, sp, sf, round((sp / max(1, st)) * 100, 1)])
    for col_idx, w in enumerate((30, 34, 10, 10, 10, 14), 1):
        ws_sum.column_dimensions[get_column_letter(col_idx)].width = max(
            ws_sum.column_dimensions[get_column_letter(col_idx)].width or 0, w
        )

    # Sheet 2: All 183 Test Results
    ws = wb.create_sheet("183 AI Chat Intent Results")
    cols = [
        "TC ID",
        "Category",
        "Sub-Category",
        "Prompt Sent",
        "Status",
        "Defect Severity",
        "Actual AI Response",
        "Evaluation / Defect Reason",
        "Expected Outcome Criteria",
        "Notes / Remarks",
        "Type",
        "Priority",
        "Requires User Data?",
        "Latency (s)",
        "Follow-up Chips",
        "Screenshot Path",
        "XML Path",
    ]
    ws.append(cols)
    for col_idx in range(1, len(cols) + 1):
        c = ws.cell(1, col_idx)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r in rows:
        st = r.get("status", "NOT VERIFIED")
        row_vals = [
            r.get("tc_id", ""),
            r.get("category", ""),
            r.get("sub_category", ""),
            r.get("prompt", ""),
            st,
            r.get("defect_severity", ""),
            r.get("actual_response", ""),
            r.get("evaluation_reason", ""),
            r.get("expected", ""),
            r.get("notes", "") or r.get("user_remark", ""),
            r.get("type", ""),
            r.get("priority", ""),
            r.get("requires_user_data", ""),
            r.get("latency_sec", ""),
            " | ".join(r.get("followup_chips") or []),
            r.get("screenshot_path", ""),
            r.get("xml_path", ""),
        ]
        ws.append(row_vals)
        cur = ws.max_row
        for c_idx in range(1, len(cols) + 1):
            ws.cell(cur, c_idx).alignment = Alignment(vertical="top", wrap_text=True)
        st_cell = ws.cell(cur, 5)
        if st == "PASS":
            st_cell.fill = pass_fill
            st_cell.font = Font(bold=True, color="274E13")
        elif st == "FAIL":
            st_cell.fill = fail_fill
            st_cell.font = Font(bold=True, color="9C0006")
        else:
            st_cell.fill = blk_fill

    widths = [10, 26, 26, 38, 10, 14, 62, 42, 46, 30, 18, 10, 20, 11, 34, 42, 38]
    for idx, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(idx)].width = w
    ws.freeze_panes = "B2"

    # Sheet 3: Defects Only
    failed_rows = [r for r in rows if r.get("status") == "FAIL"]
    ws_def = wb.create_sheet("Defects Log")
    def_cols = ["Defect ID", "TC ID", "Sub-Category", "Severity", "Prompt", "Actual Behavior", "Expected Criteria / Defect Details", "Evidence (PNG / XML)"]
    ws_def.append(def_cols)
    for col_idx in range(1, len(def_cols) + 1):
        c = ws_def.cell(1, col_idx)
        c.fill = header_fill
        c.font = header_font
    for d_idx, r in enumerate(failed_rows, 1):
        ws_def.append([
            f"BUG-KUBOO-{d_idx:03d}",
            r.get("tc_id", ""),
            r.get("sub_category", ""),
            r.get("defect_severity", "Medium"),
            r.get("prompt", ""),
            r.get("actual_response", ""),
            f"{r.get('evaluation_reason', '')} | Expected: {r.get('expected', '')}",
            f"{r.get('screenshot_path', '')} | {r.get('xml_path', '')}",
        ])
        for c_idx in range(1, len(def_cols) + 1):
            ws_def.cell(ws_def.max_row, c_idx).alignment = Alignment(vertical="top", wrap_text=True)
    for idx, w in enumerate([16, 10, 26, 12, 38, 56, 52, 44], 1):
        ws_def.column_dimensions[get_column_letter(idx)].width = w

    ExcelHyperlinkManager.save_workbook(wb, excel_out_path, base_dirs=[PROJECT_ROOT])

    # ---- 2. Markdown Execution Report ----
    exec_md_path.parent.mkdir(parents=True, exist_ok=True)
    md_lines = [
        "# Kubyn AI Chat (Kuboo) — 183 Intent Test Execution Report",
        "",
        f"- **Package:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)",
        f"- **Device:** `8e1c801` (Xiaomi Redmi 10A `220333QBI`, Android 13 / API 33)",
        f"- **Total Executed:** `{total}` | **PASS:** `{passed}` | **FAIL:** `{failed}` | **BLOCKED:** `{blocked}` | **NOT VERIFIED:** `{not_verified}`",
        f"- **Pass Rate:** `{round((passed / max(1, total)) * 100, 2)}%` | **Avg Turnaround:** `{avg_latency}s`",
        "",
        "## Coverage Breakdown by Sub-Category",
        "",
        "| Category | Sub-Category | Total | PASS | FAIL | Pass Rate |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for cat, sub in sub_order:
        sub_rows = [r for r in rows if r.get("category") == cat and r.get("sub_category") == sub]
        sp = sum(1 for r in sub_rows if r.get("status") == "PASS")
        sf = sum(1 for r in sub_rows if r.get("status") == "FAIL")
        st = len(sub_rows)
        md_lines.append(f"| {cat} | {sub} | {st} | {sp} | {sf} | {round((sp / max(1, st)) * 100, 1)}% |")

    md_lines += [
        "",
        "## Complete 183 Test Case Results",
        "",
        "| TC ID | Sub-Category | Prompt | Status | Latency | Summary / Evaluation | Evidence |",
        "|---|---|---|---|---:|---|---|",
    ]
    for r in rows:
        resp_short = (r.get("actual_response") or "").replace("\n", " ").replace("|", "\\|")[:140]
        reason = (r.get("evaluation_reason") or "").replace("|", "\\|")
        png = r.get("screenshot_path", "")
        ev_link = f"[PNG]({png})" if png else "-"
        md_lines.append(
            f"| {r['tc_id']} | {r.get('sub_category','')} | {r.get('prompt','').replace('|','\\|')} | **{r.get('status','')}** | {r.get('latency_sec',0):.1f}s | {reason} — Reply: `{resp_short}` | {ev_link} |"
        )
    exec_md_path.write_text("\n".join(md_lines), encoding="utf-8")

    # ---- 3. Markdown Defect Report ----
    defect_md_path.parent.mkdir(parents=True, exist_ok=True)
    def_lines = [
        "# Kubyn AI Chat (Kuboo) — Defect Report",
        "",
        f"Total Defects Identified Across 183 Intent Test Cases: **{len(failed_rows)}**",
        "",
    ]
    for d_idx, r in enumerate(failed_rows, 1):
        def_lines += [
            f"## BUG-KUBOO-{d_idx:03d}: {r['tc_id']} — {r.get('sub_category', '')}",
            f"- **Severity:** {r.get('defect_severity', 'Medium')} | **Priority:** {r.get('priority', 'High')}",
            f"- **Prompt Sent:** `{r.get('prompt', '')}`",
            f"- **Actual Behavior:** {r.get('actual_response', '')}",
            f"- **Failure / Gap:** {r.get('evaluation_reason', '')}",
            f"- **Expected Outcome:** {r.get('expected', '')}" + (f" (Notes: {r.get('notes')})" if r.get("notes") else ""),
            f"- **Evidence:** `{r.get('screenshot_path', '')}`, `{r.get('xml_path', '')}`",
            "",
        ]
    defect_md_path.write_text("\n".join(def_lines), encoding="utf-8")

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "blocked": blocked,
        "not_verified": not_verified,
        "pass_rate": round((passed / max(1, total)) * 100, 2),
        "avg_latency": avg_latency,
    }


if __name__ == "__main__":
    summary = generate_ai_chat_reports(
        PROJECT_ROOT / "reports/execution/kubyn_ai_chat_183_raw.json",
        PROJECT_ROOT / "reports/excel/kubyn_ai_chat_183_QA_Report.xlsx",
        PROJECT_ROOT / "reports/execution/kubyn_ai_chat_183_EXECUTION_REPORT.md",
        PROJECT_ROOT / "reports/defects/kubyn_ai_chat_183_DEFECT_REPORT.md",
    )
    print(json.dumps(summary, indent=2))
