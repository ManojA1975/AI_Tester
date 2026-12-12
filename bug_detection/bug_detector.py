# -*- coding: utf-8 -*-
"""
bug_detection/bug_detector.py
Master Defect Detection Pipeline orchestrating CrashAnalyzer, ErrorClassifier,
RootCauseAnalyzer, and DuplicateBugDetector into deduplicated structured bug reports.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .crash_analyzer import CrashAnalyzer, CrashReport
from .duplicate_bug_detector import DuplicateBugDetector, DeduplicationMatch
from .error_classifier import ErrorClassifier, ErrorClassification
from .root_cause_analyzer import RootCauseAnalyzer, RootCauseAnalysis


@dataclass
class DetectedBug:
    bug_id: str
    test_case_id: str
    screen_id: str
    module: str
    severity: str
    classification: ErrorClassification
    root_cause: RootCauseAnalysis
    dedup: DeduplicationMatch
    crash_report: Optional[CrashReport] = None
    message: str = ""
    evidence_paths: List[str] = field(default_factory=list)

    def to_defect_record(self) -> Dict[str, Any]:
        return {
            "defect_id": self.dedup.canonical_bug_id if self.dedup.is_duplicate else self.bug_id,
            "is_duplicate": self.dedup.is_duplicate,
            "duplicate_of": self.dedup.canonical_bug_id if self.dedup.is_duplicate else None,
            "test_case_id": self.test_case_id,
            "screen_id": self.screen_id,
            "module": self.module,
            "severity": self.severity,
            "error_category": self.classification.category,
            "suspected_layer": self.root_cause.suspected_layer,
            "root_cause": self.root_cause.primary_cause,
            "remediation_hint": self.root_cause.remediation_hint,
            "message": self.message,
            "evidence_paths": self.evidence_paths,
            "status": "OPEN",
        }


class BugDetector:
    """Unified defect detector transforming failed test results + runtime logs into triaged bugs."""

    def __init__(self, similarity_threshold: float = 0.72):
        self.deduplicator = DuplicateBugDetector(similarity_threshold=similarity_threshold)
        self._bug_seq = 0

    def inspect_result(
        self,
        test_result: Dict[str, Any],
        logcat_text: str = "",
        xml_source: str = "",
        package_name: str = "",
        discrepancies: Optional[List[Any]] = None,
    ) -> Optional[DetectedBug]:
        status = str(test_result.get("status") or test_result.get("Execution Status") or "").upper()
        xml_crash = CrashAnalyzer.analyze_xml_hierarchy(xml_source) if xml_source else None
        log_crash = CrashAnalyzer.analyze_logcat(logcat_text, target_package=package_name) if logcat_text else None
        active_crash = xml_crash or (log_crash if log_crash and log_crash.crashed else None)

        if status != "FAIL" and not (active_crash and active_crash.crashed) and not discrepancies:
            return None

        self._bug_seq += 1
        tcid = str(test_result.get("test_case_id") or test_result.get("Test Case ID") or f"TC-{self._bug_seq:03d}")
        actual = str(test_result.get("actual_result") or test_result.get("Actual Result") or "Assertion failed.")
        classification = ErrorClassifier.classify(actual, context={"crash_report": active_crash, **test_result})

        ev_paths = [p for p in [test_result.get("evidence_path"), test_result.get("xml_path")] if p]
        rca = RootCauseAnalyzer.analyze(
            classification_category=classification.category,
            actual_result=actual,
            crash_report=active_crash,
            discrepancies=discrepancies,
            ui_xml_excerpt=xml_source[:800],
            evidence_paths=ev_paths,
        )

        severity = "CRITICAL" if (
            (active_crash and active_crash.crashed)
            or classification.category == "SECURITY_VULNERABILITY"
            or discrepancies
        ) else ("HIGH" if classification.is_product_bug else "MEDIUM")

        bug_id = str(test_result.get("defect_id") or f"BUG-{tcid}")
        dedup = self.deduplicator.register_or_match({
            "bug_id": bug_id,
            "test_case_id": tcid,
            "screen_id": test_result.get("screen_id", ""),
            "module": test_result.get("module", "General"),
            "category": classification.category,
            "scenario": test_result.get("scenario", ""),
            "message": actual,
            "signature": active_crash.signature if active_crash else "",
        })

        return DetectedBug(
            bug_id=bug_id,
            test_case_id=tcid,
            screen_id=str(test_result.get("screen_id", "")),
            module=str(test_result.get("module", "General")),
            severity=severity,
            classification=classification,
            root_cause=rca,
            dedup=dedup,
            crash_report=active_crash,
            message=actual,
            evidence_paths=ev_paths,
        )
