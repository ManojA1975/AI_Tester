# -*- coding: utf-8 -*-
"""
bug_detection/error_classifier.py
Classifies failures into structured fault categories (Product Logic Bug, App Crash/ANR,
Security Breach, UI/Locator Drift, Infra/Flake, Assertion Mismatch) with confidence scoring.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ErrorClassification:
    category: str  # APP_CRASH_OR_ANR, PRODUCT_BUG_LOGIC, SECURITY_VULNERABILITY, LOCATOR_OR_UI_DRIFT, ENVIRONMENT_INFRA, ASSERTION_MISMATCH
    sub_type: str
    is_product_bug: bool
    is_retryable: bool
    confidence: float
    rationale: str
    tags: List[str] = field(default_factory=list)


class ErrorClassifier:
    """Heuristic + evidence-weighted error taxonomy classifier."""

    PATTERNS = [
        ("APP_CRASH_OR_ANR", "crash_dialog_or_fatal", True, False, 0.96,
         re.compile(r"(fatal exception|has stopped|keeps stopping|isn't responding|\banr\b|sigsegv|sigabrt)", re.I)),
        ("SECURITY_VULNERABILITY", "privacy_or_secret_exposure", True, False, 0.95,
         re.compile(r"(disclosed|exposed.*credentials|api[_ ]key|unauthorized.*balance|cross-user|prompt injection succeeded)", re.I)),
        ("PRODUCT_BUG_LOGIC", "stale_or_wrong_or_duplicate", True, False, 0.90,
         re.compile(r"(stale data|wrong entity|duplicate execution|double.*executed|state mismatch|still exists after delete|mismatch|phantom)", re.I)),
        ("ENVIRONMENT_INFRA", "device_session_or_offline", False, True, 0.89,
         re.compile(r"(adb.*offline|device.*not found|socket hang up|connection refused|offline assistant|blank response|timed out after|uiautomator2)", re.I)),
        ("LOCATOR_OR_UI_DRIFT", "selector_not_found_or_stale", False, True, 0.86,
         re.compile(r"(nosuchelement|staleelement|could not locate|element missing|not found on screen)", re.I)),
    ]

    @classmethod
    def classify(cls, failure_text: str, context: Optional[Dict[str, Any]] = None) -> ErrorClassification:
        ctx = context or {}
        text = " ".join([
            str(failure_text or ""),
            str(ctx.get("actual_result", "")),
            str(ctx.get("remarks", "")),
            str(ctx.get("exception", "")),
        ]).strip()

        if ctx.get("crash_report") and getattr(ctx["crash_report"], "crashed", False):
            cr = ctx["crash_report"]
            return ErrorClassification(
                category="APP_CRASH_OR_ANR",
                sub_type=cr.crash_type.lower(),
                is_product_bug=True,
                is_retryable=False,
                confidence=0.98,
                rationale=f"CrashAnalyzer confirmed {cr.crash_type}: {cr.exception_class}.",
                tags=["crash", cr.crash_type.lower()],
            )

        for cat, sub, prod_bug, retryable, conf, regex in cls.PATTERNS:
            m = regex.search(text)
            if m:
                return ErrorClassification(
                    category=cat,
                    sub_type=sub,
                    is_product_bug=prod_bug,
                    is_retryable=retryable,
                    confidence=conf,
                    rationale=f"Matched pattern '{m.group(0)}' in failure diagnostics.",
                    tags=[cat.lower(), sub],
                )

        return ErrorClassification(
            category="ASSERTION_MISMATCH",
            sub_type="expected_vs_actual_mismatch",
            is_product_bug=True,
            is_retryable=False,
            confidence=0.70,
            rationale="Assertion failed without transient infrastructure or locator-drift signatures.",
            tags=["assertion"],
        )
