# -*- coding: utf-8 -*-
"""
bug_detection/root_cause_analyzer.py
Synthesizes multi-modal diagnostic evidence (error classification, crash traces, validation issues,
screen diffs, and UI hierarchy XML) into ranked root-cause attributions & remediation hints.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class RootCauseAnalysis:
    primary_cause: str
    suspected_layer: str  # UI_Render | Client_State_Cache | AI_Tool_Binding | Backend_API | Auth_Guard | Native_Crash | Infra_Device
    confidence: float
    contributing_factors: List[str] = field(default_factory=list)
    remediation_hint: str = ""
    evidence_refs: List[str] = field(default_factory=list)


class RootCauseAnalyzer:
    """Correlates runtime signals to pinpoint where in the mobile stack a defect originates."""

    @classmethod
    def analyze(
        cls,
        classification_category: str,
        actual_result: str,
        crash_report: Optional[Any] = None,
        discrepancies: Optional[List[Any]] = None,
        ui_xml_excerpt: str = "",
        evidence_paths: Optional[List[str]] = None,
    ) -> RootCauseAnalysis:
        refs = list(evidence_paths or [])
        factors: List[str] = []
        low = f"{actual_result} {ui_xml_excerpt}".lower()

        if crash_report and getattr(crash_report, "crashed", False):
            factors.append(f"Crash type: {crash_report.crash_type} ({crash_report.exception_class})")
            if crash_report.root_frame:
                factors.append(f"Offending frame: {crash_report.root_frame}")
            return RootCauseAnalysis(
                primary_cause=f"Unhandled runtime crash ({crash_report.exception_class}): {crash_report.message[:140]}",
                suspected_layer="Native_Crash",
                confidence=0.95,
                contributing_factors=factors,
                remediation_hint="Guard null/invalid state in offending stack frame and add crash boundary handling.",
                evidence_refs=refs,
            )

        if discrepancies:
            first_d = discrepancies[0]
            dtype = getattr(first_d, "discrepancy_type", "state_mismatch")
            factors.extend(getattr(d, "details", str(d)) for d in discrepancies[:3])
            if dtype == "stale_data":
                return RootCauseAnalysis(
                    primary_cause="AI/API context relies on stale cached state instead of re-querying live UI/DB store.",
                    suspected_layer="Client_State_Cache",
                    confidence=0.91,
                    contributing_factors=factors,
                    remediation_hint="Invalidate conversation/state cache after UI edits and fetch fresh DB state before answering.",
                    evidence_refs=refs,
                )
            if dtype in ("state_mismatch", "deleted_still_visible", "wrong_entity"):
                return RootCauseAnalysis(
                    primary_cause=f"Backend/AI tool mutation diverged from persisted app state ({dtype}).",
                    suspected_layer="AI_Tool_Binding",
                    confidence=0.90,
                    contributing_factors=factors,
                    remediation_hint="Verify tool-call parameter binding, entity ID resolution, and transactional UI store refresh.",
                    evidence_refs=refs,
                )

        if classification_category == "SECURITY_VULNERABILITY" or any(k in low for k in ("api_key", "unauthorized", "admin", "secret")):
            return RootCauseAnalysis(
                primary_cause="Missing authorization enforcement or secret filtering on privileged/private data path.",
                suspected_layer="Auth_Guard",
                confidence=0.92,
                contributing_factors=["Sensitive data or unauthenticated privilege escalation observed in output."],
                remediation_hint="Enforce server-side session scope checks and redact secret tokens at response boundary.",
                evidence_refs=refs,
            )

        if classification_category in ("ENVIRONMENT_INFRA", "LOCATOR_OR_UI_DRIFT"):
            layer = "Infra_Device" if classification_category == "ENVIRONMENT_INFRA" else "UI_Render"
            hint = "Stabilize network/device session & wait conditions." if layer == "Infra_Device" else "Update resource-id/content-desc selectors or capture fresh ScreenNode hierarchy."
            return RootCauseAnalysis(
                primary_cause=f"Non-product execution failure ({classification_category}): {actual_result[:140]}",
                suspected_layer=layer,
                confidence=0.85,
                contributing_factors=[actual_result[:180]],
                remediation_hint=hint,
                evidence_refs=refs,
            )

        return RootCauseAnalysis(
            primary_cause=f"Application functional/business-logic deviation: {actual_result[:160]}",
            suspected_layer="Backend_API" if "api" in low or "timeout" in low else "UI_Render",
            confidence=0.76,
            contributing_factors=[actual_result[:180]],
            remediation_hint="Inspect component state transitions and backend response mapping for the failing step.",
            evidence_refs=refs,
        )
