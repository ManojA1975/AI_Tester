# -*- coding: utf-8 -*-
"""
test_executor/execution_engine.py
Universal Step-by-Step Test Execution Engine.
Navigates across any app's discovered Screen Graph, executes dynamic actions,
handles permission/auth gates interactively, enforces safety guardrails,
and captures genuine XML + screenshot evidence for every executed test case.
"""

import time
from pathlib import Path
from typing import Dict, Any, List, Optional

from core.action_executor import ActionExecutor
from core.app_explorer import AppExplorer
from core.assertion_engine import AssertionEngine, AssertionResult
from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.input_collector import InteractiveInputCollector, detect_required_inputs
from core.models import AppModel
from core.navigation_planner import NavigationPlanner
from core.self_locator import SelfLocator
from execution_recovery.screenshot_annotator import ScreenshotAnnotator
from .result_validator import ResultValidator
from .retry_manager import RetryManager

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class ExecutionEngine:
    def __init__(
        self,
        app_model: Optional[AppModel] = None,
        serial: Optional[str] = None,
        driver=None,
        device_manager: Optional[DeviceManager] = None,
        input_collector: Optional[InteractiveInputCollector] = None,
        evidence_dir: Optional[Path] = None,
        mock_mode: bool = False,
    ):
        self.app_model = app_model
        self.serial = serial
        self.mock_mode = mock_mode or (driver is not None and not hasattr(driver, "session_id"))
        self.dev_mgr = device_manager or (None if self.mock_mode else DeviceManager(serial=serial))
        self.driver_mgr = None if driver is not None else DriverManager.get_instance()
        self.driver = driver
        self.collector = input_collector or InteractiveInputCollector(interactive=not self.mock_mode)

        self.locator: Optional[SelfLocator] = None
        self.executor: Optional[ActionExecutor] = None
        self.assertor: Optional[AssertionEngine] = None
        self.nav_planner = NavigationPlanner(app_model) if app_model else None

        base_ev = evidence_dir or (PROJECT_ROOT / "evidence")
        self.screenshot_dir = base_ev / "screenshots"
        self.ui_xml_dir = base_ev / "xml"
        self.logs_dir = base_ev / "logs"
        for d in [self.screenshot_dir, self.ui_xml_dir, self.logs_dir]:
            d.mkdir(parents=True, exist_ok=True)

    def start(self) -> None:
        if self.driver is None and not self.mock_mode:
            if self.app_model:
                resolved_serial = self.serial or (self.dev_mgr.resolve_serial() if self.dev_mgr else "") or "auto"
                self.driver_mgr.configure_target(
                    package_name=self.app_model.package_name,
                    activity=self.app_model.launch_activity or "auto",
                    serial=resolved_serial,
                )
            if self.dev_mgr:
                self.dev_mgr.keep_awake()
            self.driver = self.driver_mgr.get_driver()

        self.locator = SelfLocator(self.driver, device_manager=self.dev_mgr)
        self.executor = ActionExecutor(self.driver, self.locator, device_manager=self.dev_mgr)
        self.assertor = AssertionEngine(self.locator)

        # Pre-seed learned coordinates from AppModel
        if self.app_model:
            for screen in self.app_model.screens.values():
                for ctrl in screen.controls:
                    if ctrl.clickable or ctrl.editable:
                        self.locator.register_fallback(ctrl.best_locator(), ctrl.center)

    def _safe_page_source(self) -> str:
        try:
            return self.driver.page_source
        except Exception as err:
            if not self.mock_mode and self.driver_mgr is not None:
                self.driver = self.driver_mgr.get_driver(force_restart=True)
                self.locator = SelfLocator(self.driver, device_manager=self.dev_mgr)
                self.executor = ActionExecutor(self.driver, self.locator, device_manager=self.dev_mgr)
                self.assertor = AssertionEngine(self.locator)
                return self.driver.page_source
            raise

    def stop(self) -> None:
        if not self.mock_mode and self.driver_mgr:
            self.driver_mgr.quit_driver()

    def capture_evidence(self, tcid: str, step_label: str = "result") -> Dict[str, Path]:
        ts = int(time.time() * 1000)
        img_file = self.screenshot_dir / f"{tcid}_{step_label}_{ts}.png"
        xml_file = self.ui_xml_dir / f"{tcid}_{step_label}_{ts}.xml"

        saved_png = False
        if self.driver and hasattr(self.driver, "save_screenshot"):
            try:
                saved_png = bool(self.driver.save_screenshot(str(img_file)))
            except Exception:
                pass
        if not saved_png and self.dev_mgr and not self.mock_mode:
            saved_png = self.dev_mgr.capture_screenshot(img_file)
        if not saved_png and not img_file.exists():
            # Minimal 1x1 PNG marker in mock mode or FLAG_SECURE fallback
            img_file.write_bytes(
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
                b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00"
                b"\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
            )

        xml_content = "<empty/>"
        if self.driver and hasattr(self.driver, "page_source"):
            try:
                xml_content = self._safe_page_source()
            except Exception as e:
                xml_content = f"<error>{e}</error>"
        xml_file.write_text(xml_content, encoding="utf-8")

        rel_img = img_file.relative_to(PROJECT_ROOT) if img_file.is_relative_to(PROJECT_ROOT) else img_file
        rel_xml = xml_file.relative_to(PROJECT_ROOT) if xml_file.is_relative_to(PROJECT_ROOT) else xml_file
        return {"screenshot": rel_img, "ui_xml": rel_xml}

    def _current_screen_id(self) -> str:
        if not self.app_model or not self.driver:
            return ""
        try:
            xml = self._safe_page_source()
            controls = SelfLocator.extract_controls_from_xml(xml, target_package=self.app_model.package_name)
            fp = AppExplorer.compute_fingerprint(controls, self.app_model.package_name)
            for sid, node in self.app_model.screens.items():
                if node.fingerprint == fp:
                    return sid
        except Exception:
            pass
        return ""

    def _resolve_live_gate_if_any(self) -> None:
        if not self.driver or not self.executor:
            return
        try:
            xml = self._safe_page_source()
            pkg = self.app_model.package_name if self.app_model else None
            controls = SelfLocator.extract_controls_from_xml(xml, target_package=pkg)
            reqs = detect_required_inputs(xml, controls, screen_id="SCR-LIVE")
            if not reqs:
                return
            primary = reqs[0]
            if primary.input_mode == "permission_dialog":
                allow = self.collector.get_input(primary).lower() != "deny"
                self.executor.handle_os_permission_dialog(allow=allow)
            elif primary.input_mode == "keypad":
                val = self.collector.get_input(primary)
                if val:
                    self.executor.tap_keypad_sequence(val)
                    time.sleep(1.0)
        except Exception:
            pass

    def _navigate_to_screen(self, target_sid: str) -> bool:
        if not target_sid or not self.nav_planner:
            return True
        self._resolve_live_gate_if_any()
        curr_sid = self._current_screen_id()
        if curr_sid == target_sid:
            return True

        path = self.nav_planner.find_path(curr_sid, target_sid) if curr_sid else None
        if path is None:
            # Try pressing back first (keeps unlocked in-app session without re-triggering PIN)
            for _ in range(2):
                self.executor.press_back()
                self._resolve_live_gate_if_any()
                curr_sid = self._current_screen_id()
                if curr_sid == target_sid:
                    return True
                path = self.nav_planner.find_path(curr_sid, target_sid) if curr_sid else None
                if path is not None:
                    break

        if path is None and self.app_model:
            if self.dev_mgr and not self.mock_mode:
                self.dev_mgr.launch_app(self.app_model.package_name, self.app_model.launch_activity or None)
                time.sleep(1.2)
                self._resolve_live_gate_if_any()
            curr_sid = self._current_screen_id()
            if curr_sid == target_sid:
                return True
            path = self.nav_planner.find_path(curr_sid, target_sid) if curr_sid else None
            if path is None:
                path = self.nav_planner.find_path_from_root(target_sid)

        if not path and curr_sid != target_sid:
            return False

        for edge in path:
            if edge.action_type == "scroll_tap" and not self.mock_mode:
                for _ in range(2):
                    if self.locator.exists(edge.trigger_locator, timeout_sec=0.8):
                        break
                    self.executor.scroll_down()
            ok = self.executor.tap(edge.trigger_locator, timeout_sec=0.5 if self.mock_mode else 3.0)
            if not ok:
                return False
            if not self.mock_mode:
                time.sleep(0.8)
            self._resolve_live_gate_if_any()

        final_sid = self._current_screen_id()
        return (final_sid == target_sid) or (len(path) == 0 and curr_sid == target_sid) or (self.app_model is None)

    def execute_test_case(self, tc: Dict[str, Any]) -> Dict[str, Any]:
        """Executes a test case step-by-step and strictly validates expected results."""
        t0 = time.time()
        tcid = tc.get("Test Case ID", "TC-000")
        module = tc.get("Module", "General")
        test_type = tc.get("Test Type", "Functional")
        screen_id = tc.get("Screen ID", "")
        scenario = tc.get("Test Scenario", "")
        expected = tc.get("Expected Result", "")
        priority = tc.get("Priority", "P1")
        action_steps: List[Dict[str, Any]] = tc.get("action_steps", [])

        # Backwards-compatible fallback if test case has no explicit action_steps
        if not action_steps:
            action_steps = [{"action": "assert_element", "locator": screen_id.lower().replace("scr-", "")}]

        # Pre-check safety steps
        for st in action_steps:
            if st.get("action") == "blocked_safety":
                ev = self.capture_evidence(tcid, "blocked_safety")
                return ResultValidator.evaluate(
                    None, tcid, scenario, ev["screenshot"], xml_path=ev["ui_xml"],
                    is_blocked=True, blocked_reason=st.get("reason", "Protected destructive action."),
                    module=module, test_type=test_type, screen_id=screen_id,
                    expected=expected, priority=priority, duration_sec=time.time() - t0,
                )

        last_assertion: Optional[AssertionResult] = None
        last_failed_locator: str = ""
        for step in action_steps:
            act = step.get("action", "")

            if act == "navigate_to":
                target_sid = step.get("screen_id", screen_id)
                reached = RetryManager.execute_with_retry(
                    lambda: self._navigate_to_screen(target_sid),
                    max_retries=1,
                    delay_sec=0.5,
                    recovery_fn=self._resolve_live_gate_if_any,
                )
                if not reached:
                    ev = self.capture_evidence(tcid, "nav_unresolved")
                    return ResultValidator.evaluate(
                        None, tcid, scenario, ev["screenshot"], xml_path=ev["ui_xml"],
                        not_verified_reason=f"Navigation to target screen '{target_sid}' could not be completed reliably.",
                        module=module, test_type=test_type, screen_id=screen_id,
                        expected=expected, priority=priority, duration_sec=time.time() - t0,
                    )

            elif act == "tap":
                loc = step.get("locator", "")
                ok = self.executor.tap(loc, timeout_sec=0.5 if self.mock_mode else 2.5)
                if not ok and not self.mock_mode:
                    self.executor.scroll_down()
                    ok = self.executor.tap(loc, timeout_sec=2.0)
                if not ok:
                    last_failed_locator = loc
                    last_assertion = AssertionResult(
                        False,
                        f"Control '{loc}' is clickable and responds.",
                        f"Failed to locate or tap '{loc}'.",
                        "Control tap failed.",
                    )
                    break
                if not self.mock_mode:
                    time.sleep(0.5)

            elif act == "type_text":
                loc = step.get("locator", "")
                text_val = step.get("text", "")
                ok = self.executor.type_text(loc, text_val)
                if not ok:
                    last_failed_locator = loc
                    last_assertion = AssertionResult(
                        False,
                        f"Input field '{loc}' accepts text entry.",
                        f"Could not type into '{loc}'.",
                        "Input entry failed.",
                    )
                    break

            elif act == "scroll_down":
                self.executor.scroll_down()

            elif act == "scroll_up":
                self.executor.scroll_up()

            elif act == "press_back":
                self.executor.press_back()

            elif act == "background_resume":
                pkg = step.get("package", self.app_model.package_name if self.app_model else "")
                if self.dev_mgr and not self.mock_mode and pkg:
                    self.dev_mgr.background_and_resume(pkg)
                    time.sleep(1.0)
                    self._resolve_live_gate_if_any()

            elif act == "assert_element":
                loc = step.get("locator", "")
                last_assertion = self.assertor.assert_element_present(loc, timeout_sec=0.5 if self.mock_mode else 2.5)
                if not last_assertion.passed and not self.mock_mode:
                    self.executor.scroll_down()
                    last_assertion = self.assertor.assert_element_present(loc, timeout_sec=2.0)
                if not last_assertion.passed:
                    last_failed_locator = loc
                    break

            elif act == "assert_text_contains":
                loc = step.get("locator", "")
                last_assertion = self.assertor.assert_text_contains(
                    loc, step.get("text", ""), timeout_sec=0.5 if self.mock_mode else 3.0
                )
                if not last_assertion.passed:
                    last_failed_locator = loc
                    break

            elif act == "assert_no_crash":
                xml = self._safe_page_source() if self.driver else ""
                last_assertion = AssertionEngine.assert_no_crash_dialog(xml)
                if not last_assertion.passed:
                    break

            elif act == "assert_touch_targets":
                xml = self._safe_page_source() if self.driver else ""
                pkg = self.app_model.package_name if self.app_model else None
                ctrls = SelfLocator.extract_controls_from_xml(xml, screen_id=screen_id, target_package=pkg)
                last_assertion = AssertionEngine.assert_touch_target_sizes(ctrls, min_px=44)
                if not last_assertion.passed:
                    break

            elif act == "assert_flag_secure":
                if self.mock_mode:
                    ev = self.capture_evidence(tcid, "mock_skip_flag_secure")
                    return ResultValidator.evaluate(
                        None, tcid, scenario, ev["screenshot"], xml_path=ev["ui_xml"],
                        not_verified_reason="FLAG_SECURE enforcement requires physical device SurfaceFlinger verification.",
                        module=module, test_type=test_type, screen_id=screen_id,
                        expected=expected, priority=priority, duration_sec=time.time() - t0,
                    )
                try:
                    self.driver.get_screenshot_as_png()
                    last_assertion = AssertionResult(
                        False,
                        "Sensitive screen enforces FLAG_SECURE and blocks screenshot capture.",
                        "Screenshot succeeded; FLAG_SECURE is NOT enforced on sensitive screen.",
                        "Missing FLAG_SECURE window protection.",
                    )
                except Exception as sec_err:
                    blocked = "secure" in str(sec_err).lower()
                    last_assertion = AssertionResult(
                        blocked,
                        "Sensitive screen enforces FLAG_SECURE.",
                        "FLAG_SECURE active: screenshot blocked as expected." if blocked else str(sec_err),
                        "" if blocked else "Unexpected screenshot error.",
                    )

            elif act == "assert_app_foreground":
                pkg = step.get("package", "")
                if self.mock_mode:
                    curr = self.driver.current_package
                elif self.dev_mgr:
                    curr = self.dev_mgr.get_foreground_activity()
                else:
                    curr = ""
                ok = pkg in curr
                last_assertion = AssertionResult(
                    ok,
                    f"Package '{pkg}' stays in foreground.",
                    f"Foreground check returned '{curr}'.",
                    "" if ok else "App exited foreground unexpectedly.",
                )

        if last_assertion is None:
            xml = self.driver.page_source if self.driver else ""
            last_assertion = AssertionEngine.assert_no_crash_dialog(xml)

        ev = self.capture_evidence(tcid, "verified" if last_assertion.passed else "failed")
        orig_shot = ev["screenshot"]
        effective_shot = orig_shot
        annotation_info: Optional[Dict[str, Any]] = None
        if not last_assertion.passed:
            ann = ScreenshotAnnotator.annotate_if_issue(
                screenshot_path=orig_shot,
                test_case_id=tcid,
                status="FAIL",
                xml_path=ev["ui_xml"],
                failed_locator=last_failed_locator,
                actual_result=last_assertion.actual,
                failure_message=last_assertion.message,
                expected=last_assertion.expected,
                scenario=scenario,
                base_dir=PROJECT_ROOT,
            )
            annotation_info = ann.to_dict()
            if ann.annotated and ann.annotated_path:
                effective_shot = Path(ann.annotated_path)

        return ResultValidator.evaluate(
            last_assertion, tcid, scenario, effective_shot, xml_path=ev["ui_xml"],
            module=module, test_type=test_type, screen_id=screen_id,
            expected=expected, priority=priority, duration_sec=time.time() - t0,
            original_evidence_path=orig_shot,
            failed_locator=last_failed_locator,
            annotation_info=annotation_info,
        )
