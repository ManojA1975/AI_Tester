# -*- coding: utf-8 -*-
"""Universal Negative & Input Validation Test Suite."""

from core.ai_reasoner import AIReasoner
from core.input_collector import InteractiveInputCollector, UserInputNeededError, detect_required_inputs
from core.models import UIControl


def test_dynamic_negative_input_suggestions_by_field_type():
    email_ctrl = UIControl(control_id="C1", screen_id="S1", resource_id="input_email", hint="Email", editable=True)
    amt_ctrl = UIControl(control_id="C2", screen_id="S1", resource_id="input_amount", hint="Amount", editable=True)

    email_inputs = AIReasoner.suggest_test_inputs(email_ctrl)
    amt_inputs = AIReasoner.suggest_test_inputs(amt_ctrl)

    assert "@" in email_inputs["valid"]
    assert email_inputs["invalid_format"] == "not-an-email@"
    assert amt_inputs["zero"] == "0"
    assert amt_inputs["invalid_format"].startswith("-")


def test_non_interactive_collector_raises_when_otp_missing(mock_driver):
    otp_xml = '<hierarchy><android.widget.EditText resource-id="otp_box" hint="Enter OTP" bounds="[0,0][400,100]" focusable="true" enabled="true" /></hierarchy>'
    ctrls = [UIControl(control_id="C1", screen_id="S1", resource_id="otp_box", hint="Enter OTP", editable=True, bounds="[0,0][400,100]", width=400, height=100)]
    reqs = detect_required_inputs(otp_xml, ctrls, screen_id="S1")
    assert reqs and reqs[0].field_key == "otp"

    collector = InteractiveInputCollector(interactive=False)
    try:
        collector.get_input(reqs[0])
        assert False, "Expected UserInputNeededError when OTP is missing in non-interactive mode"
    except UserInputNeededError as err:
        assert err.requirement.field_key == "otp"
