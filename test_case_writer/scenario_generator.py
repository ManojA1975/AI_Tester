# -*- coding: utf-8 -*-
"""
test_case_writer/scenario_generator.py
Universal Scenario Generator producing multi-discipline scenarios directly from
any ScreenNode, UIControl set, and multi-screen AppModel journey.
"""

from typing import List, Dict, Any
from core.ai_reasoner import AIReasoner
from core.models import ScreenNode, UIControl, AppModel


class ScenarioGenerator:
    @staticmethod
    def generate_scenarios_for_screen(screen: ScreenNode, app_model: AppModel) -> List[Dict[str, Any]]:
        scenarios: List[Dict[str, Any]] = []
        sid = screen.screen_id
        sname = screen.screen_name

        # 1. Functional: Screen reachability, stability, and primary content rendering
        verify_locators = [c.best_locator() for c in screen.controls if c.label()][:3]
        scenarios.append({
            "screen_id": sid,
            "module": screen.module,
            "feature": f"{sname} Loading",
            "scenario": f"Verify '{sname}' ({sid}) opens without crash or ANR and renders core UI controls",
            "test_type": "Functional",
            "priority": "P0",
            "expected": f"Screen '{sname}' loads cleanly with expected controls visible and zero crash dialogs.",
            "action_steps": [
                {"action": "navigate_to", "screen_id": sid},
                {"action": "assert_no_crash"},
            ] + [{"action": "assert_element", "locator": loc} for loc in verify_locators[:1]],
        })

        # 2. Functional / UI: Cover EVERY safe interactive clickable control on the screen
        safe_clickables = [c for c in screen.controls if c.clickable and not c.editable and not c.is_destructive and c.label()]
        for ctrl in safe_clickables:
            loc = ctrl.best_locator()
            lbl = ctrl.label()
            scenarios.append({
                "screen_id": sid,
                "module": screen.module,
                "feature": f"Control Interaction: {lbl}",
                "scenario": f"Verify clicking '{lbl}' on '{sname}' responds smoothly without freezing or crashing",
                "test_type": "Functional",
                "priority": "P1",
                "expected": f"Tapping '{lbl}' performs responsive UI feedback or transition cleanly.",
                "action_steps": [
                    {"action": "navigate_to", "screen_id": sid},
                    {"action": "assert_element", "locator": loc},
                    {"action": "tap", "locator": loc},
                    {"action": "assert_no_crash"},
                ],
            })

        # 3. Positive, Negative & Boundary: Cover EVERY Editable Input Field
        editables = [c for c in screen.controls if c.editable]
        for ctrl in editables:
            loc = ctrl.best_locator()
            lbl = ctrl.label() or "Input Field"
            test_inputs = AIReasoner.suggest_test_inputs(ctrl)

            # Positive valid input
            scenarios.append({
                "screen_id": sid,
                "module": screen.module,
                "feature": f"Input Validation: {lbl}",
                "scenario": f"Verify '{lbl}' accepts valid input on '{sname}' without UI crash",
                "test_type": "Functional",
                "priority": "P1",
                "test_data": f"Valid value: {test_inputs['valid']}",
                "expected": f"Field '{lbl}' accepts valid input cleanly.",
                "action_steps": [
                    {"action": "navigate_to", "screen_id": sid},
                    {"action": "type_text", "locator": loc, "text": test_inputs["valid"]},
                    {"action": "assert_no_crash"},
                ],
            })

            # Negative invalid/empty input
            neg_val = test_inputs.get("invalid_format", test_inputs.get("whitespace", "   "))
            scenarios.append({
                "screen_id": sid,
                "module": screen.module,
                "feature": f"Negative Validation: {lbl}",
                "scenario": f"Verify '{lbl}' handles invalid/empty input gracefully on '{sname}'",
                "test_type": "Negative",
                "priority": "P1",
                "test_data": f"Invalid value: '{neg_val}'",
                "expected": "App rejects invalid input or stays stable without crashing.",
                "action_steps": [
                    {"action": "navigate_to", "screen_id": sid},
                    {"action": "type_text", "locator": loc, "text": neg_val},
                    {"action": "assert_no_crash"},
                ],
            })

            # Boundary long input
            bnd_val = test_inputs.get("boundary_long", "X" * 120)
            scenarios.append({
                "screen_id": sid,
                "module": screen.module,
                "feature": f"Boundary Validation: {lbl}",
                "scenario": f"Verify '{lbl}' handles boundary length input gracefully on '{sname}'",
                "test_type": "Boundary",
                "priority": "P2",
                "test_data": f"Boundary length: {len(bnd_val)} chars",
                "expected": "App truncates or rejects oversized input cleanly without crash.",
                "action_steps": [
                    {"action": "navigate_to", "screen_id": sid},
                    {"action": "type_text", "locator": loc, "text": bnd_val},
                    {"action": "assert_no_crash"},
                ],
            })

        # 4. Scrollable Container Check
        if any(c.scrollable for c in screen.controls):
            scenarios.append({
                "screen_id": sid,
                "module": screen.module,
                "feature": f"Scroll Behavior: {sname}",
                "scenario": f"Verify vertical scrolling works smoothly on '{sname}' without visual freezing",
                "test_type": "UI",
                "priority": "P2",
                "expected": "Scroll gesture completes cleanly with zero crash or ANR.",
                "action_steps": [
                    {"action": "navigate_to", "screen_id": sid},
                    {"action": "scroll_down"},
                    {"action": "assert_no_crash"},
                    {"action": "scroll_up"},
                ],
            })

        # 5. Accessibility Audit (Labels & Touch Targets)
        scenarios.append({
            "screen_id": sid,
            "module": screen.module,
            "feature": f"Accessibility: {sname}",
            "scenario": f"Verify interactive controls on '{sname}' satisfy minimum 44px touch targets",
            "test_type": "Accessibility",
            "priority": "P2",
            "expected": "Interactive touch targets meet minimum size guidelines.",
            "action_steps": [
                {"action": "navigate_to", "screen_id": sid},
                {"action": "assert_touch_targets", "screen_id": sid},
            ],
        })

        # 6. Security: Sensitive Screen Protection
        if screen.is_sensitive:
            scenarios.append({
                "screen_id": sid,
                "module": screen.module,
                "feature": f"Security Protection: {sname}",
                "scenario": f"Verify sensitive screen '{sname}' enforces secure display protection (FLAG_SECURE)",
                "test_type": "Security",
                "priority": "P0",
                "expected": "Sensitive screen blocks unauthorized screenshot capture via FLAG_SECURE.",
                "action_steps": [
                    {"action": "navigate_to", "screen_id": sid},
                    {"action": "assert_flag_secure"},
                ],
            })

        # 7. Safety Guardrail: Protected Destructive Controls
        destructive = [c for c in screen.controls if c.is_destructive]
        for dctrl in destructive[:2]:
            scenarios.append({
                "screen_id": sid,
                "module": screen.module,
                "feature": f"Safety Guardrail: {dctrl.label()}",
                "scenario": f"Protected action '{dctrl.label()}' on '{sname}' blocked from automated execution",
                "test_type": "Security",
                "priority": "P0",
                "expected": f"Destructive/irreversible action '{dctrl.destructive_reason}' must remain untouched (BLOCKED).",
                "action_steps": [
                    {"action": "blocked_safety", "reason": f"Safety guardrail protected '{dctrl.label()}' ({dctrl.destructive_reason})."}
                ],
            })

        return scenarios

    @staticmethod
    def generate_journey_scenarios(app_model: AppModel) -> List[Dict[str, Any]]:
        """Generates cross-screen integration, session, and regression journey scenarios."""
        journeys = AIReasoner.synthesize_user_journeys(app_model)
        scenarios: List[Dict[str, Any]] = []

        for j in journeys:
            sids = j["screen_ids"]
            steps = []
            for sid in sids[:4]:
                steps.append({"action": "navigate_to", "screen_id": sid})
                steps.append({"action": "assert_no_crash"})

            scenarios.append({
                "screen_id": sids[0] if sids else app_model.root_screen_id,
                "module": "End-to-End Integration",
                "feature": j["name"],
                "scenario": j["description"],
                "test_type": j["journey_type"],
                "priority": "P0",
                "expected": "All screens in journey transition reliably and preserve stability.",
                "action_steps": steps,
            })

        # App background/foreground session persistence scenario
        if app_model.root_screen_id:
            scenarios.append({
                "screen_id": app_model.root_screen_id,
                "module": "Session & Lifecycle",
                "feature": "Background & Foreground Persistence",
                "scenario": f"Verify '{app_model.app_name}' resumes cleanly into foreground after backgrounding",
                "test_type": "Regression",
                "priority": "P0",
                "expected": "App returns to active package state cleanly after backgrounding without crash.",
                "action_steps": [
                    {"action": "background_resume", "package": app_model.package_name},
                    {"action": "assert_app_foreground", "package": app_model.package_name},
                    {"action": "assert_no_crash"},
                ],
            })

        return scenarios
