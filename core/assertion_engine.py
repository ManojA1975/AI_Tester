# -*- coding: utf-8 -*-
"""
core/assertion_engine.py
Universal Assertion Engine for verifying UI elements, text, screen transitions,
stability (no crash/ANR), accessibility touch targets, and security properties.
"""

from typing import Dict, Any, List, Optional
from .models import UIControl


class AssertionResult:
    def __init__(self, passed: bool, expected: str, actual: str, message: str = ""):
        self.passed = passed
        self.expected = expected
        self.actual = actual
        self.message = message

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": "PASS" if self.passed else "FAIL",
            "expected": self.expected,
            "actual": self.actual,
            "message": self.message,
        }


class AssertionEngine:
    def __init__(self, self_locator):
        self.locator = self_locator

    def assert_element_present(self, target_identifier: str, timeout_sec: float = 4.0) -> AssertionResult:
        exists = self.locator.exists(target_identifier, timeout_sec=timeout_sec)
        expected = f"Element '{target_identifier}' is visible and displayed on screen."
        actual = (
            f"Element '{target_identifier}' was verified present."
            if exists
            else f"Element '{target_identifier}' was NOT found on screen."
        )
        return AssertionResult(exists, expected, actual, message="" if exists else "Element visibility assertion failed.")

    def assert_text_contains(self, target_identifier: str, expected_substring: str, timeout_sec: float = 4.0) -> AssertionResult:
        actual_text = self.locator.get_text(target_identifier, timeout_sec=timeout_sec)
        expected = f"Element '{target_identifier}' contains text '{expected_substring}'."
        if actual_text is None:
            return AssertionResult(False, expected, f"Element '{target_identifier}' not found.", "Element missing.")
        passed = expected_substring.lower() in actual_text.lower()
        actual = f"Element '{target_identifier}' text is '{actual_text}'."
        return AssertionResult(passed, expected, actual, message="" if passed else f"Expected '{expected_substring}' in '{actual_text}'.")

    def assert_text_equals(self, target_identifier: str, expected_text: str, timeout_sec: float = 4.0) -> AssertionResult:
        actual_text = self.locator.get_text(target_identifier, timeout_sec=timeout_sec)
        expected = f"Element '{target_identifier}' exact text is '{expected_text}'."
        if actual_text is None:
            return AssertionResult(False, expected, f"Element '{target_identifier}' not found.", "Element missing.")
        passed = actual_text.strip() == expected_text.strip()
        actual = f"Element text is '{actual_text.strip()}'."
        return AssertionResult(passed, expected, actual, message="" if passed else f"Expected '{expected_text}', got '{actual_text}'.")

    @staticmethod
    def assert_screen_changed(before_fingerprint: str, after_fingerprint: str, context: str = "action") -> AssertionResult:
        changed = bool(before_fingerprint and after_fingerprint and before_fingerprint != after_fingerprint)
        expected = f"UI state transitions cleanly after {context}."
        actual = (
            f"Screen transitioned ({before_fingerprint[:8]} -> {after_fingerprint[:8]})."
            if changed
            else f"UI remained static ({before_fingerprint[:8]})."
        )
        return AssertionResult(changed, expected, actual, message="" if changed else "No UI transition detected.")

    @staticmethod
    def assert_no_crash_dialog(xml_source: str) -> AssertionResult:
        low = (xml_source or "").lower()
        crash_markers = ("has stopped", "keeps stopping", "isn't responding", "app isn't responding", "close app")
        hit = next((m for m in crash_markers if m in low), None)
        expected = "Application remains stable without OS crash or ANR system dialog."
        actual = f"OS crash/ANR dialog detected: '{hit}'." if hit else "No crash or ANR dialog observed in hierarchy."
        return AssertionResult(hit is None, expected, actual, message="" if hit is None else f"App crashed: {hit}")

    @staticmethod
    def assert_touch_target_sizes(controls: List[UIControl], min_px: int = 44) -> AssertionResult:
        """Checks clickable controls for dangerously tiny touch targets."""
        interactive = [c for c in controls if c.clickable and c.width > 0 and c.height > 0]
        undersized = [c.label() or c.control_id for c in interactive if c.width < min_px or c.height < min_px]
        expected = f"All clickable controls satisfy minimum touch dimension >= {min_px}px."
        if not interactive:
            return AssertionResult(True, expected, "No measurable clickable controls on screen.")
        passed = len(undersized) == 0
        actual = (
            f"All {len(interactive)} clickable controls meet >= {min_px}px threshold."
            if passed
            else f"{len(undersized)}/{len(interactive)} undersized targets: {', '.join(undersized[:5])}"
        )
        return AssertionResult(passed, expected, actual, message="" if passed else "Accessibility touch target violation.")

    @staticmethod
    def assert_accessibility_labels(controls: List[UIControl]) -> AssertionResult:
        """Checks that clickable controls have either readable text or content-desc."""
        interactive = [c for c in controls if c.clickable]
        unlabeled = [c.resource_id or c.control_id for c in interactive if not (c.text or c.content_desc or c.hint)]
        expected = "Interactive buttons and controls expose text or content-description for TalkBack."
        if not interactive:
            return AssertionResult(True, expected, "No interactive controls to audit.")
        passed = len(unlabeled) == 0
        actual = (
            f"All {len(interactive)} clickable controls have accessible labels."
            if passed
            else f"{len(unlabeled)}/{len(interactive)} clickable controls lack text/content-desc: {', '.join(unlabeled[:5])}"
        )
        return AssertionResult(passed, expected, actual, message="" if passed else "Missing accessibility labels.")
