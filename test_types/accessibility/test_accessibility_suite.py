# -*- coding: utf-8 -*-
"""Universal Accessibility Audit Test Suite."""

from core.assertion_engine import AssertionEngine
from core.self_locator import SelfLocator
from test_types.conftest import MOCK_SCREENS_XML


def test_touch_target_and_label_audits():
    ctrls = SelfLocator.extract_controls_from_xml(MOCK_SCREENS_XML["dashboard"], screen_id="SCR-DASH")
    size_res = AssertionEngine.assert_touch_target_sizes(ctrls, min_px=44)
    label_res = AssertionEngine.assert_accessibility_labels(ctrls)
    assert size_res.passed is True
    assert label_res.passed is True
