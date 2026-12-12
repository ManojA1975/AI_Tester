# -*- coding: utf-8 -*-
"""
test_executor/result_validator.py
Validates execution assertions and produces normalized test result & defect records
with strict status taxonomy (PASS / FAIL / BLOCKED / NOT VERIFIED / NOT RUN) and PII redaction.
"""

from pathlib import Path
from typing import Dict, Any, Optional

from core.input_collector import redact_value


class ResultValidator:
    @staticmethod
    def evaluate(
        assertion_result,
        tcid: str,
        scenario: str,
        evidence_path: Path,
        xml_path: Optional[Path] = None,
        is_blocked: bool = False,
        blocked_reason: Optional[str] = None,
        not_verified_reason: Optional[str] = None,
        module: str = "General",
        test_type: str = "Functional",
        screen_id: str = "",
        expected: str = "",
        priority: str = "P1",
        defect_id: Optional[str] = None,
        duration_sec: float = 0.0,
        original_evidence_path: Optional[Path] = None,
        failed_locator: str = "",
        annotation_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Evaluates assertion outcome and returns a structured, redacted test result record."""
        ev_str = str(evidence_path.as_posix())
        orig_str = str(original_evidence_path.as_posix()) if original_evidence_path else ev_str
        xml_str = str(xml_path.as_posix()) if xml_path else ""

        if is_blocked:
            return {
                "test_case_id": tcid,
                "module": module,
                "test_type": test_type,
                "screen_id": screen_id,
                "priority": priority,
                "scenario": scenario,
                "expected": expected,
                "status": "BLOCKED",
                "actual_result": f"BLOCKED: {blocked_reason}",
                "blocked_reason": blocked_reason,
                "defect_id": None,
                "remarks": "Protected by framework safety or hardware guardrail.",
                "evidence_path": ev_str,
                "original_evidence_path": orig_str,
                "xml_path": xml_str,
                "duration_sec": round(duration_sec, 2),
            }

        if not_verified_reason is not None or assertion_result is None:
            reason = not_verified_reason or "Precondition or navigation path could not be completed on current screen state."
            return {
                "test_case_id": tcid,
                "module": module,
                "test_type": test_type,
                "screen_id": screen_id,
                "priority": priority,
                "scenario": scenario,
                "expected": expected,
                "status": "NOT VERIFIED",
                "actual_result": reason,
                "blocked_reason": None,
                "defect_id": None,
                "remarks": "Action incomplete or verification insufficient.",
                "evidence_path": ev_str,
                "original_evidence_path": orig_str,
                "xml_path": xml_str,
                "duration_sec": round(duration_sec, 2),
            }

        status = "PASS" if assertion_result.passed else "FAIL"
        auto_defect = defect_id or (f"BUG-{tcid}" if status == "FAIL" else None)
        clean_actual = redact_value("output", assertion_result.actual)

        record: Dict[str, Any] = {
            "test_case_id": tcid,
            "module": module,
            "test_type": test_type,
            "screen_id": screen_id,
            "priority": priority,
            "scenario": scenario,
            "expected": expected,
            "status": status,
            "actual_result": clean_actual,
            "blocked_reason": None,
            "defect_id": auto_defect,
            "remarks": "Verified with explicit UI assertion." if status == "PASS" else (assertion_result.message or "Assertion failed."),
            "evidence_path": ev_str,
            "original_evidence_path": orig_str,
            "xml_path": xml_str,
            "duration_sec": round(duration_sec, 2),
        }
        if failed_locator:
            record["failed_locator"] = failed_locator
        if annotation_info is not None:
            record["annotation_info"] = annotation_info
        return record
