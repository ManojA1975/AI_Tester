# -*- coding: utf-8 -*-
"""Universal UI & Layout Verification Test Suite."""

from core.assertion_engine import AssertionEngine
from core.self_locator import SelfLocator
from test_types.conftest import MOCK_SCREENS_XML


def test_crash_dialog_detector():
    clean = AssertionEngine.assert_no_crash_dialog(MOCK_SCREENS_XML["dashboard"])
    crashed = AssertionEngine.assert_no_crash_dialog('<TextView text="Demo App keeps stopping" />')
    assert clean.passed is True
    assert crashed.passed is False


def test_bounds_and_center_extraction_universal():
    ctrls = SelfLocator.extract_controls_from_xml(MOCK_SCREENS_XML["form"], screen_id="SCR-FORM")
    assert any(c.center == (360, 565) for c in ctrls if "Save" in c.label())
