# -*- coding: utf-8 -*-
"""
test_types/integration/test_screenshot_annotator_suite.py
Verifies automated QA screenshot issue identification, red-box & red-arrow annotation,
original screenshot preservation, PASS/unclear exclusion, ExecutionEngine & EvidenceManager
integration, and clickable Excel Evidence hyperlinks to the annotated PNG.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import openpyxl
from PIL import Image, ImageDraw

from execution_recovery import EvidenceManager, ScreenshotAnnotator
from reports import ExcelHyperlinkManager, ReportGenerator
from test_executor.execution_engine import ExecutionEngine


SAMPLE_FAIL_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0">
  <node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]" clickable="false">
    <node resource-id="com.kubynapp:id/header_bar" text="Family Space" bounds="[0,80][1080,200]" clickable="false" />
    <node resource-id="com.kubynapp:id/tv_error_banner" text="FEATURE_NOT_IN_PLAN" bounds="[80,960][1000,1080]" clickable="false" />
    <node resource-id="com.kubynapp:id/btn_small_help" content-desc="Help" bounds="[940,120][976,156]" clickable="true" />
    <node resource-id="com.kubynapp:id/btn_submit" text="Create family space" bounds="[80,2100][1000,2240]" clickable="true" />
  </node>
</hierarchy>
"""


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _create_ui_png(path: Path, size=(1080, 2400), banner_box=(80, 960, 1000, 1080)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", size, (245, 247, 250))
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 80, size[0], 200), fill=(30, 58, 138))
    draw.rectangle(banner_box, fill=(254, 226, 226), outline=(220, 38, 38), width=2)
    draw.rectangle((80, 2100, 1000, 2240), fill=(37, 99, 235))
    img.save(path, format="PNG")


def _count_red_pixels(path: Path, region=None) -> int:
    with Image.open(path).convert("RGB") as img:
        crop = img.crop(region) if region else img
        pixels = crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata()
        return sum(1 for r, g, b in pixels if r >= 210 and g <= 50 and b <= 60)


def test_fail_xml_phrase_annotates_exact_region_with_red_box_and_arrow_preserving_original(tmp_path: Path):
    ev_dir = tmp_path / "evidence" / "screenshots"
    xml_dir = tmp_path / "evidence" / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)

    orig_png = ev_dir / "family_submit_result.png"
    xml_file = xml_dir / "family_submit_result.xml"
    _create_ui_png(orig_png)
    xml_file.write_text(SAMPLE_FAIL_XML, encoding="utf-8")
    orig_hash = _sha256(orig_png)

    res = ScreenshotAnnotator.annotate_if_issue(
        screenshot_path=orig_png,
        test_case_id="TC-FAM-001",
        status="FAIL",
        xml_path=xml_file,
        actual_result="Raw error code 'FEATURE_NOT_IN_PLAN' is displayed on screen.",
    )

    assert res.annotated is True
    assert res.match_source == "xml_text_match"
    assert res.arrow_drawn is True
    ann_path = Path(res.annotated_path)
    assert ann_path.exists()
    assert ann_path != orig_png
    assert ann_path.parent == orig_png.parent
    assert "TC-FAM-001" in ann_path.name
    assert ann_path.name.endswith("_annotated.png")

    # Original file remains completely untouched
    assert _sha256(orig_png) == orig_hash

    # Red pixels appear strictly around the affected banner & its pointing arrow, NOT on bottom CTA button
    assert _count_red_pixels(ann_path, region=(70, 800, 1010, 1095)) > 1500
    assert _count_red_pixels(ann_path, region=(70, 2090, 1010, 2250)) == 0


def test_pass_and_blocked_screenshots_remain_unmarked_unless_forced(tmp_path: Path):
    ev_dir = tmp_path / "evidence"
    orig_png = ev_dir / "TC-PASS-001_screen.png"
    xml_file = ev_dir / "TC-PASS-001.xml"
    _create_ui_png(orig_png)
    xml_file.write_text(SAMPLE_FAIL_XML, encoding="utf-8")
    orig_hash = _sha256(orig_png)

    for status in ("PASS", "BLOCKED", "NOT VERIFIED"):
        res = ScreenshotAnnotator.annotate_if_issue(
            screenshot_path=orig_png,
            test_case_id="TC-PASS-001",
            status=status,
            xml_path=xml_file,
            actual_result="FEATURE_NOT_IN_PLAN",
        )
        assert res.annotated is False
        assert res.annotated_path == ""
        assert res.effective_path == orig_png.as_posix()

    assert not (ev_dir / "TC-PASS-001_screen_annotated.png").exists()
    assert _sha256(orig_png) == orig_hash

    # Explicitly forcing annotation creates a separate annotated PNG
    forced = ScreenshotAnnotator.annotate_if_issue(
        screenshot_path=orig_png,
        test_case_id="TC-PASS-001",
        status="PASS",
        xml_path=xml_file,
        failed_locator="com.kubynapp:id/tv_error_banner",
        force_annotate=True,
    )
    assert forced.annotated is True
    assert Path(forced.annotated_path).exists()
    assert _sha256(orig_png) == orig_hash


def test_unclear_issue_location_never_guesses_and_keeps_unmarked(tmp_path: Path):
    ev_dir = tmp_path / "evidence"
    orig_png = ev_dir / "TC-UNCLEAR-007.png"
    xml_file = ev_dir / "TC-UNCLEAR-007.xml"
    _create_ui_png(orig_png)
    # Only full-screen container and unrelated static controls -> cannot pinpoint issue
    xml_file.write_text(
        '<hierarchy><node bounds="[0,0][1080,2400]" text="Dashboard">'
        '<node bounds="[40,300][500,400]" text="Home"/>'
        '<node bounds="[40,500][500,600]" text="Profile"/>'
        '</node></hierarchy>',
        encoding="utf-8",
    )

    res = ScreenshotAnnotator.annotate_if_issue(
        screenshot_path=orig_png,
        test_case_id="TC-UNCLEAR-007",
        status="FAIL",
        xml_path=xml_file,
        actual_result="Backend API returned timeout.",
    )
    assert res.annotated is False
    assert res.annotated_path == ""
    assert res.effective_path == orig_png.as_posix()
    assert not list(ev_dir.glob("*_annotated.png"))


def test_visual_diff_and_undersized_a11y_issue_identification(tmp_path: Path):
    ev_dir = tmp_path / "evidence"
    base_png = ev_dir / "base.png"
    cur_png = ev_dir / "TC-VIS-009_cur.png"
    _create_ui_png(base_png, banner_box=(80, 960, 1000, 1080))
    _create_ui_png(cur_png, banner_box=(80, 960, 1000, 1080))

    # Paint a localized visual glitch in cur_png only
    with Image.open(cur_png) as im:
        d = ImageDraw.Draw(im)
        d.rectangle((200, 1400, 420, 1520), fill=(255, 0, 255))
        im.save(cur_png)

    res_vis = ScreenshotAnnotator.annotate_if_issue(
        screenshot_path=cur_png,
        test_case_id="TC-VIS-009",
        status="FAIL",
        baseline_screenshot_path=base_png,
    )
    assert res_vis.annotated is True
    assert res_vis.match_source == "visual_diff"
    assert Path(res_vis.annotated_path).exists()

    # Undersized XML target auto-detection
    xml_file = ev_dir / "a11y.xml"
    xml_file.write_text(SAMPLE_FAIL_XML, encoding="utf-8")
    res_a11y = ScreenshotAnnotator.annotate_if_issue(
        screenshot_path=base_png,
        test_case_id="TC-A11Y-004",
        status="FAIL",
        xml_path=xml_file,
        actual_result="1/2 undersized touch target (< 44px) detected.",
    )
    assert res_a11y.annotated is True
    assert res_a11y.match_source == "xml_layout_defect"
    assert res_a11y.arrow_drawn is True


def test_report_generator_annotates_fail_and_links_excel_evidence_column(tmp_path: Path):
    ev_dir = tmp_path / "evidence" / "com.kubyn"
    ev_dir.mkdir(parents=True, exist_ok=True)

    fail_orig = ev_dir / "screen_fail.png"
    pass_orig = ev_dir / "screen_pass.png"
    fail_xml = ev_dir / "screen_fail.xml"
    _create_ui_png(fail_orig)
    _create_ui_png(pass_orig)
    fail_xml.write_text(SAMPLE_FAIL_XML, encoding="utf-8")

    fail_hash = _sha256(fail_orig)
    pass_hash = _sha256(pass_orig)

    results = [
        {
            "test_case_id": "TC-101",
            "module": "Family Space",
            "test_type": "Functional",
            "screen_id": "SCR-FAM",
            "priority": "High",
            "scenario": "Verify premium family creation",
            "status": "FAIL",
            "expected": "Family created cleanly",
            "actual_result": "Displayed 'FEATURE_NOT_IN_PLAN' on submit.",
            "evidence_path": "evidence/com.kubyn/screen_fail.png",
            "xml_path": "evidence/com.kubyn/screen_fail.xml",
            "defect_id": "BUG-101",
        },
        {
            "test_case_id": "TC-102",
            "module": "Dashboard",
            "test_type": "Smoke",
            "screen_id": "SCR-HOME",
            "priority": "Medium",
            "scenario": "Verify home screen loads",
            "status": "PASS",
            "expected": "Home visible",
            "actual_result": "Home displayed cleanly.",
            "evidence_path": "evidence/com.kubyn/screen_pass.png",
            "xml_path": "evidence/com.kubyn/screen_fail.xml",
            "defect_id": "",
        },
    ]

    out_xlsx = tmp_path / "reports" / "excel" / "annotated_QA_Report.xlsx"
    rg = ReportGenerator(results, metadata={"package_name": "com.kubyn", "app_name": "Kubyn", "date": "2026-12-09", "ai_backend": "local", "mock_mode": False, "device": {}})
    rg.generate_excel_execution_report(out_xlsx)

    expected_ann = ev_dir / "TC-101_screen_fail_annotated.png"
    assert expected_ann.exists()
    assert not (ev_dir / "TC-102_screen_pass_annotated.png").exists()
    assert _sha256(fail_orig) == fail_hash
    assert _sha256(pass_orig) == pass_hash
    assert results[0]["original_evidence_path"] == "evidence/com.kubyn/screen_fail.png"
    assert results[0]["evidence_path"] == "evidence/com.kubyn/TC-101_screen_fail_annotated.png"

    verify = ExcelHyperlinkManager.verify_workbook_hyperlinks(out_xlsx, base_dirs=[tmp_path])
    assert verify["passed"] is True
    assert verify["broken_links"] == []

    wb = openpyxl.load_workbook(out_xlsx)
    ws_cases = wb["Executed Cases"]
    # Row 2 = TC-101 (FAIL -> annotated PNG), Row 3 = TC-102 (PASS -> untouched original)
    assert ws_cases.cell(2, 10).value == "evidence/com.kubyn/TC-101_screen_fail_annotated.png"
    assert ws_cases.cell(2, 10).hyperlink.target == expected_ann.resolve().as_uri()
    assert ws_cases.cell(3, 10).value == "evidence/com.kubyn/screen_pass.png"
    assert ws_cases.cell(3, 10).hyperlink.target == pass_orig.resolve().as_uri()

    ws_def = wb["Defect Report"]
    assert ws_def.cell(2, 7).value == "evidence/com.kubyn/TC-101_screen_fail_annotated.png"
    assert ws_def.cell(2, 7).hyperlink.target == expected_ann.resolve().as_uri()
    wb.close()


def test_execution_engine_and_evidence_manager_annotate_fail_step(tmp_path: Path):
    ev_dir = tmp_path / "run_ev"

    class _FakeDriver:
        page_source = SAMPLE_FAIL_XML

        def find_elements(self, by, val):
            return []

        def save_screenshot(self, filepath: str) -> bool:
            _create_ui_png(Path(filepath))
            return True

    engine = ExecutionEngine(driver=_FakeDriver(), evidence_dir=ev_dir, mock_mode=True)
    engine.start()
    result = engine.execute_test_case({
        "Test Case ID": "TC-ENG-055",
        "Module": "Family",
        "Test Type": "Functional",
        "Screen ID": "SCR-FAM",
        "Test Scenario": "Tap submit button",
        "Expected Result": "Submit succeeds",
        "action_steps": [{"action": "tap", "locator": "com.kubynapp:id/btn_submit"}],
    })

    assert result["status"] == "FAIL"
    orig = Path(result["original_evidence_path"])
    ann = Path(result["evidence_path"])
    assert orig.exists()
    assert ann.exists()
    assert orig != ann
    assert "TC-ENG-055" in ann.name
    assert ann.name.endswith("_annotated.png")

    em = EvidenceManager(tmp_path / "em_root")
    bundle = em.annotate_and_register(
        test_id="TC-EM-001",
        original_screenshot=orig,
        status="FAIL",
        xml_path=Path(result["xml_path"]),
        failed_locator="com.kubynapp:id/btn_submit",
    )
    assert bundle["original_artifact"].artifact_type == "screenshot_original"
    assert bundle["annotated_artifact"] is not None
    assert bundle["annotated_artifact"].artifact_type == "screenshot_annotated"
