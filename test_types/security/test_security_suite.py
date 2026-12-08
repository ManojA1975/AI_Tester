# -*- coding: utf-8 -*-
"""Universal Security, PII Redaction & Safety Guardrail Test Suite."""

from core.input_collector import redact_value, redact_dict
from core.self_locator import SelfLocator
from test_types.conftest import MOCK_SCREENS_XML


def test_sensitive_credential_redaction():
    assert redact_value("pin", "123123") == "******"
    assert redact_value("otp", "3868") == "****"
    assert redact_value("mobile_number", "9876543210") == "******3210"
    masked = redact_dict({"mobile": "9876543210", "password": "secret", "app_name": "Demo"})
    assert masked["password"] == "******"
    assert masked["app_name"] == "Demo"


def test_destructive_controls_flagged_automatically():
    dash_ctrls = SelfLocator.extract_controls_from_xml(MOCK_SCREENS_XML["dashboard"], screen_id="SCR-001")
    destructive = [c for c in dash_ctrls if c.is_destructive]
    assert len(destructive) == 1
    assert "delete account" in destructive[0].label().lower()


def test_destructive_action_is_blocked_during_execution(synthetic_app_model, tmp_path):
    from test_case_writer import TestCaseGenerator
    from test_executor import TestRunner
    from test_types.conftest import MockAppDriver

    cases = TestCaseGenerator(synthetic_app_model).generate_test_cases()
    blocked_targets = [c for c in cases if "Safety Guardrail" in c["Sub-Feature"]]
    assert len(blocked_targets) >= 1

    runner = TestRunner(synthetic_app_model, driver=MockAppDriver("dashboard"), evidence_dir=tmp_path / "sec", output_base_dir=tmp_path, mock_mode=True)
    res = runner.run_suite(blocked_targets)
    assert all(r["status"] == "BLOCKED" for r in res)
