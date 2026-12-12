# -*- coding: utf-8 -*-
"""
test_types/integration/test_excel_hyperlinks.py
Verifies ExcelHyperlinkManager across all supported evidence formats
(PNG, JPG, PDF, JSON, XML, TXT, LOG), missing-file safety, formatting preservation,
retrofitting existing workbooks, and live ReportGenerator / ExcelWriter integration.
"""

from pathlib import Path
from PIL import Image
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from core.models import AppModel, ScreenNode
from reports import ExcelHyperlinkManager, ReportGenerator
from test_case_writer import ExcelWriter


def test_hyperlink_manager_supports_all_evidence_extensions_and_skips_missing(tmp_path: Path):
    ev = tmp_path / "evidence"
    ev.mkdir(parents=True)

    # Create real sample evidence files of every required extension
    png_file = ev / "shot.png"
    jpg_file = ev / "shot.jpg"
    Image.new("RGB", (20, 20), (10, 120, 220)).save(png_file)
    Image.new("RGB", (20, 20), (220, 120, 10)).save(jpg_file)

    pdf_file = ev / "statement.pdf"
    pdf_file.write_bytes(b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n")
    json_file = ev / "results.json"
    json_file.write_text('{"status": "PASS"}', encoding="utf-8")
    xml_file = ev / "dump.xml"
    xml_file.write_text("<hierarchy/>", encoding="utf-8")
    txt_file = ev / "notes.txt"
    txt_file.write_text("evidence log text", encoding="utf-8")
    log_file = ev / "adb_logcat.log"
    log_file.write_text("12-08 I/Kubyn: OK\n", encoding="utf-8")

    # Build a formatted sample workbook with valid + missing files + Bug IDs + Status styles
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sample Report"
    headers = ["Bug ID", "Status", "Format", "Evidence File"]
    ws.append(headers)

    pass_fill = PatternFill("solid", fgColor="DCFCE7")
    thin = Side(style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    rows = [
        ("BUG-001", "PASS", "PNG", "evidence/shot.png"),
        ("BUG-002", "PASS", "JPG", "evidence/shot.jpg"),
        ("BUG-003", "FAIL", "PDF", "evidence/statement.pdf"),
        ("BUG-004", "PASS", "JSON", "evidence/results.json"),
        ("BUG-005", "FAIL", "XML", "evidence/dump.xml"),
        ("BUG-006", "PASS", "TXT", "evidence/notes.txt"),
        ("BUG-007", "FAIL", "LOG", "evidence/adb_logcat.log"),
        ("BUG-008", "FAIL", "MISSING", "evidence/does_not_exist.png"),
    ]
    for r_idx, (bug_id, st, fmt, path_str) in enumerate(rows, 2):
        ws.append([bug_id, st, fmt, path_str])
        st_cell = ws.cell(r_idx, 2)
        st_cell.fill = pass_fill
        ev_cell = ws.cell(r_idx, 4)
        ev_cell.font = Font(name="Segoe UI", size=10, bold=False)
        ev_cell.border = border
        ev_cell.alignment = Alignment(vertical="center")

    # Pre-seed a broken stale link on missing row to verify cleanup
    ws.cell(9, 4).hyperlink = "file:///C:/nonexistent/broken_stale.png"

    out_xlsx = tmp_path / "reports" / "excel" / "sample_QA_Report.xlsx"
    saved_path, audit = ExcelHyperlinkManager.save_workbook(wb, out_xlsx, base_dirs=[tmp_path])

    assert saved_path.exists()
    assert audit.hyperlinks_applied == 7
    assert audit.broken_links_removed == 1
    assert audit.missing_files == ["evidence/does_not_exist.png"]
    assert audit.linked_by_extension == {
        "png": 1, "jpg": 1, "pdf": 1, "json": 1, "xml": 1, "txt": 1, "log": 1
    }

    # Verify saved workbook preserves sheets, columns, formatting, values, and targets exist
    verify = ExcelHyperlinkManager.verify_workbook_hyperlinks(saved_path, base_dirs=[tmp_path])
    assert verify["passed"] is True
    assert verify["total_hyperlinks"] == 7
    assert verify["broken_links"] == []
    assert verify["unlinked_missing_files_count"] == 1

    wb_check = openpyxl.load_workbook(saved_path)
    ws_check = wb_check["Sample Report"]
    assert [c.value for c in ws_check[1]] == headers
    assert ws_check.cell(2, 1).value == "BUG-001"
    assert ws_check.cell(2, 2).fill.start_color.rgb == pass_fill.start_color.rgb
    assert ws_check.cell(2, 4).font.name == "Segoe UI"
    assert ws_check.cell(2, 4).font.underline == "single"
    assert ws_check.cell(2, 4).hyperlink.target == png_file.resolve().as_uri()
    assert ws_check.cell(4, 4).hyperlink.target == pdf_file.resolve().as_uri()
    assert ws_check.cell(5, 4).hyperlink.target == json_file.resolve().as_uri()
    assert ws_check.cell(8, 4).hyperlink.target == log_file.resolve().as_uri()
    assert ws_check.cell(9, 4).hyperlink is None
    wb_check.close()


def test_report_generator_auto_applies_hyperlinks_for_future_reports(tmp_path: Path):
    ev_dir = tmp_path / "evidence" / "com.sample"
    ev_dir.mkdir(parents=True)
    png_path = ev_dir / "screen1.png"
    xml_path = ev_dir / "screen1.xml"
    Image.new("RGB", (10, 10), (0, 0, 0)).save(png_path)
    xml_path.write_text("<hierarchy/>", encoding="utf-8")

    app = AppModel(
        package_name="com.sample",
        app_name="SampleApp",
        screens={"SCR-1": ScreenNode(screen_id="SCR-1", fingerprint="fp1", screenshot_path=str(png_path))},
    )
    results = [
        {
            "test_case_id": "SAMP-001",
            "module": "Auth",
            "test_type": "Functional",
            "screen_id": "SCR-1",
            "priority": "P0",
            "scenario": "Sample pass",
            "status": "FAIL",
            "expected": "Loads",
            "actual_result": "Mismatch",
            "evidence_path": str(png_path),
            "xml_path": str(xml_path),
            "defect_id": "BUG-SAMP-001",
            "blocked_reason": None,
            "remarks": "",
        }
    ]
    out_xlsx = tmp_path / "reports" / "excel" / "future_exec.xlsx"
    ReportGenerator(results, app_model=app).generate_excel_execution_report(out_xlsx)

    ver = ExcelHyperlinkManager.verify_workbook_hyperlinks(out_xlsx, base_dirs=[tmp_path])
    assert ver["passed"] is True
    assert ver["total_hyperlinks"] == 4  # Executed Cases (png + xml) + Defect Report (png) + Coverage Matrix (png)
    assert ver["broken_links"] == []
