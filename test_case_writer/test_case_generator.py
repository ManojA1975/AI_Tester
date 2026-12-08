# -*- coding: utf-8 -*-
"""
test_case_writer/test_case_generator.py
Synthesizes RequirementAnalyzer and ScenarioGenerator outputs into executable,
app-independent TestCase records with human-readable steps AND structured action steps.
"""

from typing import List, Dict, Any, Optional
from core.ai_reasoner import AIReasoner
from core.models import AppModel
from .requirement_analyzer import RequirementAnalyzer
from .scenario_generator import ScenarioGenerator


class TestCaseGenerator:
    __test__ = False

    def __init__(self, app_model: AppModel, ai_reasoner: Optional[AIReasoner] = None):
        self.app_model = app_model
        self.ai = ai_reasoner or AIReasoner()
        self.analyzer = RequirementAnalyzer(app_model=app_model)
        self.scenario_gen = ScenarioGenerator()

    @staticmethod
    def _format_human_steps(action_steps: List[Dict[str, Any]]) -> str:
        lines = []
        for idx, st in enumerate(action_steps, 1):
            act = st.get("action", "step")
            if act == "navigate_to":
                lines.append(f"{idx}. Navigate to screen {st.get('screen_id')}.")
            elif act == "tap":
                lines.append(f"{idx}. Tap control '{st.get('locator')}'.")
            elif act == "type_text":
                lines.append(f"{idx}. Enter text into '{st.get('locator')}'.")
            elif act == "assert_element":
                lines.append(f"{idx}. Verify '{st.get('locator')}' is visible.")
            elif act == "assert_no_crash":
                lines.append(f"{idx}. Verify zero crash or ANR dialogs.")
            elif act == "assert_touch_targets":
                lines.append(f"{idx}. Audit touch target dimensions on {st.get('screen_id')}.")
            elif act == "assert_flag_secure":
                lines.append(f"{idx}. Verify FLAG_SECURE prevents screenshot capture.")
            elif act == "background_resume":
                lines.append(f"{idx}. Background app and relaunch '{st.get('package')}'.")
            elif act == "blocked_safety":
                lines.append(f"{idx}. Intercepted by Safety Guardrail: {st.get('reason')}")
            else:
                lines.append(f"{idx}. Execute '{act}'.")
        return "\n".join(lines)

    def generate_test_cases(self, test_types_filter: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Generates structured executable test cases dynamically from discovered AppModel."""
        pkg_prefix = "".join(c for c in self.app_model.app_name.upper() if c.isalnum())[:4] or "APP"
        all_scenarios: List[Dict[str, Any]] = []

        # Per-screen scenarios
        for screen in self.app_model.screens.values():
            all_scenarios.extend(self.scenario_gen.generate_scenarios_for_screen(screen, self.app_model))

        # Cross-screen journey scenarios
        all_scenarios.extend(self.scenario_gen.generate_journey_scenarios(self.app_model))

        if test_types_filter:
            allowed = {t.strip().lower() for t in test_types_filter}
            all_scenarios = [s for s in all_scenarios if s.get("test_type", "").lower() in allowed]

        test_cases: List[Dict[str, Any]] = []
        for idx, sc in enumerate(all_scenarios, 1):
            tc_id = f"{pkg_prefix}-TC-{idx:03d}"
            action_steps = sc.get("action_steps", [])
            test_cases.append({
                "Test Case ID": tc_id,
                "Module": sc.get("module", "General"),
                "Sub-Feature": sc.get("feature", sc.get("screen_id", "")),
                "Screen ID": sc.get("screen_id", ""),
                "Test Scenario": sc["scenario"],
                "Test Steps": self._format_human_steps(action_steps),
                "Test Data": sc.get("test_data", "Dynamic runtime profile"),
                "Expected Result": sc["expected"],
                "Actual Result": "Not executed",
                "Execution Status": "NOT RUN",
                "Test Type": sc.get("test_type", "Functional"),
                "Priority": sc.get("priority", "P1"),
                "action_steps": action_steps,
            })

        return test_cases
