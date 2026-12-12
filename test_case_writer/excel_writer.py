# -*- coding: utf-8 -*-
"""
test_case_writer/excel_writer.py
Generates cleanly styled, multi-sheet Test Plan Excel workbooks without code duplication.
"""

from collections import defaultdict
from pathlib import Path
from typing import List, Dict, Any

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from reports.excel_hyperlink_manager import ExcelHyperlinkManager, PROJECT_ROOT


FONT_FAMILY = "Segoe UI"
HEADER_FILL = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
HEADER_FONT = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name=FONT_FAMILY, size=9)
THIN_BORDER = Border(
    left=Side(style="thin", color="D1D5DB"),
    right=Side(style="thin", color="D1D5DB"),
    top=Side(style="thin", color="D1D5DB"),
    bottom=Side(style="thin", color="D1D5DB"),
)

TEST_CASE_COLUMNS = [
    "Test Case ID",
    "Module",
    "Sub-Feature",
    "Screen ID",
    "Test Scenario",
    "Test Steps",
    "Test Data",
    "Expected Result",
    "Actual Result",
    "Execution Status",
    "Test Type",
    "Priority",
]


class ExcelWriter:
    @staticmethod
    def _populate_test_sheet(ws, cases: List[Dict[str, Any]]) -> None:
        ws.views.sheetView[0].showGridLines = True
        for col_idx, col_name in enumerate(TEST_CASE_COLUMNS, 1):
            c = ws.cell(row=1, column=col_idx, value=col_name)
            c.fill = HEADER_FILL
            c.font = HEADER_FONT
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = THIN_BORDER

        for r_idx, tc in enumerate(cases, 2):
            for c_idx, key in enumerate(TEST_CASE_COLUMNS, 1):
                cell = ws.cell(row=r_idx, column=c_idx, value=tc.get(key, ""))
                cell.font = BODY_FONT
                cell.border = THIN_BORDER
                cell.alignment = Alignment(vertical="top", wrap_text=True)

        for col in ws.columns:
            max_len = max((len(str(cell.value or "").splitlines()[0]) if cell.value else 0) for cell in col[:40])
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 48)

    @classmethod
    def write_workbook(cls, test_cases: List[Dict[str, Any]], output_path: Path, app_name: str = "Android App") -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        wb = openpyxl.Workbook()

        # Sheet 1: Executive Test Plan Summary
        ws_sum = wb.active
        ws_sum.title = "Test Plan Overview"
        ws_sum["A1"] = f"{app_name.upper()} — DYNAMICALLY GENERATED TEST PLAN"
        ws_sum["A1"].font = Font(name=FONT_FAMILY, size=14, bold=True, color="1B365D")
        ws_sum["A3"] = "Module"
        ws_sum["B3"] = "Planned Test Cases"
        for col in (1, 2):
            ws_sum.cell(3, col).fill = HEADER_FILL
            ws_sum.cell(3, col).font = HEADER_FONT
            ws_sum.cell(3, col).border = THIN_BORDER

        mod_groups = defaultdict(list)
        for tc in test_cases:
            mod_groups[tc.get("Module", "General")].append(tc)

        for r_idx, (mod_name, cases) in enumerate(sorted(mod_groups.items()), 4):
            ws_sum.cell(r_idx, 1, value=mod_name).border = THIN_BORDER
            ws_sum.cell(r_idx, 2, value=len(cases)).border = THIN_BORDER

        ws_sum.column_dimensions["A"].width = 38
        ws_sum.column_dimensions["B"].width = 22

        # Sheet 2: Master Test Cases
        ws_master = wb.create_sheet("Master Test Cases")
        cls._populate_test_sheet(ws_master, test_cases)

        # Module Sheets (Excel limits sheet titles to 31 chars)
        used_titles = {"Test Plan Overview", "Master Test Cases"}
        for mod_name, cases in sorted(mod_groups.items()):
            clean_title = "".join(ch for ch in mod_name if ch not in r"[]:*?/\\")[:28].strip() or "Module"
            candidate = clean_title
            suffix = 1
            while candidate in used_titles:
                candidate = f"{clean_title[:25]}_{suffix}"
                suffix += 1
            used_titles.add(candidate)
            ws_mod = wb.create_sheet(title=candidate)
            cls._populate_test_sheet(ws_mod, cases)

        ExcelHyperlinkManager.save_workbook(wb, output_path, base_dirs=[PROJECT_ROOT])
        return output_path
