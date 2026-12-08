# -*- coding: utf-8 -*-
"""
core/app_explorer.py
Autonomous, App-Independent Android UI Explorer.
Given any package name, launches the app, resolves permissions/auth interactively,
explores screens via bounded graph traversal, learns element locators, and builds a complete AppModel.
"""

import hashlib
import json
import re
import time
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Any

from .action_executor import ActionExecutor
from .ai_reasoner import AIReasoner
from .device_manager import DeviceManager
from .driver_manager import DriverManager
from .input_collector import InteractiveInputCollector, detect_required_inputs, redact_value
from .models import AppModel, NavigationEdge, ScreenNode, UIControl
from .self_locator import SelfLocator


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class AppExplorer:
    def __init__(
        self,
        package_name: str,
        serial: Optional[str] = None,
        apk_path: Optional[Path] = None,
        driver=None,
        device_manager: Optional[DeviceManager] = None,
        input_collector: Optional[InteractiveInputCollector] = None,
        ai_reasoner: Optional[AIReasoner] = None,
        evidence_root: Optional[Path] = None,
        max_screens: int = 20,
        max_depth: int = 4,
    ):
        self.package_name = package_name
        self.apk_path = apk_path
        self.is_mock = driver is not None and not hasattr(driver, "session_id")
        self.dev_mgr = None if self.is_mock else (device_manager or DeviceManager(serial=serial))
        self.driver_mgr = DriverManager.get_instance() if driver is None else None
        self.driver = driver
        self.locator: Optional[SelfLocator] = None
        self.executor: Optional[ActionExecutor] = None
        self.collector = input_collector or InteractiveInputCollector(interactive=not self.is_mock)
        self.ai = ai_reasoner or AIReasoner()
        self.max_screens = max_screens
        self.max_depth = max_depth
        self.step_delay = 0.0 if self.is_mock else 1.0

        pkg_slug = re.sub(r"[^a-zA-Z0-9_.-]+", "_", package_name)
        run_tag = time.strftime("run_%Y%m%d_%H%M%S")
        self.evidence_dir = evidence_root or (PROJECT_ROOT / "evidence" / pkg_slug / run_tag / "discovery")
        self.xml_dir = self.evidence_dir / "xml"
        self.png_dir = self.evidence_dir / "screenshots"
        self.xml_dir.mkdir(parents=True, exist_ok=True)
        self.png_dir.mkdir(parents=True, exist_ok=True)

        self.screens_by_fp: Dict[str, ScreenNode] = {}
        self.screens_by_id: Dict[str, ScreenNode] = {}
        self.edges: List[NavigationEdge] = []
        self.edge_keys: Set[Tuple[str, str, str]] = set()
        self.screen_counter = 0
        self.detected_input_logs: List[Dict[str, Any]] = []

    @staticmethod
    def compute_fingerprint(controls: List[UIControl], package_name: str) -> str:
        """
        Computes a structural fingerprint invariant to clocks, dates, balances, tickers,
        and single-element toggles so identical screens always resolve to one canonical ID.
        """
        tokens: List[str] = [package_name]
        interactive = [c for c in controls if c.clickable or c.editable or c.checkable or c.scrollable]
        source_list = interactive if interactive else controls[:25]
        for c in source_list[:45]:
            short_cls = c.class_name.split(".")[-1]
            rid_tail = c.resource_id.split("/")[-1] if c.resource_id else ""
            raw = c.label()
            # Strip numbers, currency symbols, dates, and private-use icon glyphs
            lbl = re.sub(r"[\d₹$€£,\.:/]+", "#", raw)
            lbl = "".join(ch for ch in lbl if ord(ch) < 0xE000)[:24].strip()
            # Prefer resource_id over volatile ticker labels when present
            ident = rid_tail if rid_tail else lbl
            tokens.append(f"{short_cls}:{ident}:{c.semantic_role}")
        sig = "|".join(tokens)
        return hashlib.sha1(sig.encode("utf-8", errors="ignore")).hexdigest()[:16]

    def _init_session(self) -> Tuple[str, Dict[str, Any]]:
        if self.driver is None:
            resolved_serial = self.dev_mgr.resolve_serial() if self.dev_mgr else "auto"
            self.driver_mgr.configure_target(
                package_name=self.package_name,
                serial=resolved_serial or "auto",
                apk_path=self.apk_path,
            )
            if self.dev_mgr:
                self.dev_mgr.keep_awake()
            self.driver = self.driver_mgr.get_driver()

        self.locator = SelfLocator(self.driver, device_manager=self.dev_mgr)
        self.executor = ActionExecutor(self.driver, self.locator, device_manager=self.dev_mgr)
        if self.is_mock or not self.dev_mgr:
            return "", {"serial": "mock", "connected": True}
        dev_info = self.dev_mgr.get_device_info()
        launch_act = self.dev_mgr.resolve_launchable_activity(self.package_name) if self.dev_mgr.is_connected() else ""
        return launch_act or "", dev_info

    def _safe_page_source(self) -> str:
        """Reads live page_source, auto-recovering the Appium UiAutomator2 session if MIUI kills instrumentation."""
        try:
            return self.driver.page_source
        except Exception as err:
            if not self.is_mock and self.driver_mgr is not None:
                print(f"[AppExplorer] Recovering UiAutomator2 session after driver error: {err}", flush=True)
                self.driver = self.driver_mgr.get_driver(force_restart=True)
                self.locator = SelfLocator(self.driver, device_manager=self.dev_mgr)
                self.executor = ActionExecutor(self.driver, self.locator, device_manager=self.dev_mgr)
                return self.driver.page_source
            raise

    def _capture_live_state(self, label: str, xml_snapshot: Optional[str] = None) -> Tuple[str, str, str]:
        """Saves XML hierarchy snapshot & captures screenshot safely (handles FLAG_SECURE)."""
        xml = xml_snapshot if xml_snapshot is not None else ""
        if not xml:
            try:
                xml = self._safe_page_source()
            except Exception:
                pass
        xml_file = self.xml_dir / f"{label}.xml"
        xml_file.write_text(xml, encoding="utf-8")

        png_file = self.png_dir / f"{label}.png"
        saved_png = False
        try:
            saved_png = bool(self.driver.save_screenshot(str(png_file)))
        except Exception:
            if self.dev_mgr and self.dev_mgr.is_connected():
                saved_png = self.dev_mgr.capture_screenshot(png_file)
        if not saved_png and not png_file.exists():
            # Keep empty marker absent or write minimal notice only if screenshot blocked
            pass

        rel_xml = str(xml_file.relative_to(PROJECT_ROOT)).replace("\\", "/") if xml_file.is_relative_to(PROJECT_ROOT) else str(xml_file)
        rel_png = (
            str(png_file.relative_to(PROJECT_ROOT)).replace("\\", "/")
            if png_file.exists() and png_file.is_relative_to(PROJECT_ROOT)
            else ("BLOCKED_FLAG_SECURE" if not png_file.exists() else str(png_file))
        )
        return xml, rel_xml, rel_png

    def _register_screen(self, xml: str, activity_name: str = "") -> ScreenNode:
        controls = SelfLocator.extract_controls_from_xml(xml, screen_id="TMP", target_package=self.package_name)
        fp = self.compute_fingerprint(controls, self.package_name)
        if fp in self.screens_by_fp:
            return self.screens_by_fp[fp]

        self.screen_counter += 1
        sid = f"SCR-{self.screen_counter:03d}"
        for c in controls:
            c.screen_id = sid
            c.control_id = c.control_id.replace("TMP-", f"{sid}-", 1)
            if c.clickable or c.editable:
                self.locator.register_fallback(c.best_locator(), c.center)

        texts = []
        seen_t: Set[str] = set()
        for c in controls:
            # Prefer real human labels/texts over framework root IDs
            t = (c.text or c.content_desc or c.hint or "").strip()
            if t and t not in seen_t:
                seen_t.add(t)
                texts.append(t)

        cls_meta = self.ai.classify_screen(sid, self.package_name, controls, texts)
        _, xml_rel, png_rel = self._capture_live_state(sid, xml_snapshot=xml)

        node = ScreenNode(
            screen_id=sid,
            fingerprint=fp,
            module=cls_meta["module"],
            screen_name=cls_meta["screen_name"],
            screen_role=cls_meta["screen_role"],
            is_sensitive=cls_meta["is_sensitive"],
            activity=activity_name,
            summary=cls_meta["summary"],
            controls=controls,
            texts=texts[:40],
            xml_path=xml_rel,
            screenshot_path=png_rel,
            element_count=len(controls),
            interactive_count=sum(1 for c in controls if c.clickable or c.editable or c.checkable),
            visited_at=time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        self.screens_by_fp[fp] = node
        self.screens_by_id[sid] = node
        print(f"[AppExplorer] Discovered {sid}: '{node.screen_name}' ({node.module}, controls={node.element_count}, interactive={node.interactive_count})", flush=True)
        return node

    def _handle_gate_if_needed(self, node: ScreenNode, xml: str) -> bool:
        """
        Detects if current screen is an OS permission dialog, onboarding welcome, PIN keypad, OTP screen, or login gate.
        Interactively collects required inputs and submits to advance exploration.
        Returns True if an action was executed to advance past a gate.
        """
        reqs = detect_required_inputs(xml, node.controls, screen_id=node.screen_id)
        if not reqs:
            if node.screen_role == "onboarding":
                cta = [
                    c for c in node.controls
                    if c.clickable and any(k in c.label().lower() for k in ("get started", "let's start", "lets start", "start", "continue", "skip", "next"))
                ]
                if cta:
                    self.executor.tap(cta[0].best_locator(), timeout_sec=0.5 if self.is_mock else 3.0)
                    if self.step_delay:
                        time.sleep(self.step_delay)
                    return True
            return False

        for r in reqs:
            self.detected_input_logs.append(r.to_dict())

        primary = reqs[0]
        if primary.input_mode == "permission_dialog":
            choice = self.collector.get_input(primary)
            allow = choice.lower() != "deny"
            return self.executor.handle_os_permission_dialog(allow=allow)

        if primary.input_mode == "dialog_confirm":
            choice = self.collector.get_input(primary)
            if choice.lower() in ("continue", "yes", "y", "ok", "allow"):
                ok = self.executor.tap("Continue here", timeout_sec=3.0)
                if self.step_delay:
                    time.sleep(self.step_delay * 1.5)
                return ok
            self.executor.tap("Cancel", timeout_sec=2.0)
            return False

        if primary.input_mode == "keypad":
            val = self.collector.get_input(primary)
            if val:
                ok = self.executor.tap_keypad_sequence(val, delay_sec=0.0 if self.is_mock else 0.35)
                if self.step_delay:
                    time.sleep(self.step_delay)
                return ok
            return False

        # Editable form gates (mobile / email / username / password / OTP)
        acted = False
        for req in reqs:
            val = self.collector.get_input(req)
            if val:
                if req.input_mode == "otp_boxes":
                    otp_ctrl = next((c for c in node.controls if c.best_locator() == req.control_locator), None)
                    if otp_ctrl and self.dev_mgr and otp_ctrl.width > 0:
                        x1, y1, x2, y2 = SelfLocator.parse_bounds(otp_ctrl.bounds)
                        tap_x = x1 + max(20, otp_ctrl.width // 8)
                        tap_y = (y1 + y2) // 2
                        self.dev_mgr.tap_coordinates(tap_x, tap_y)
                        time.sleep(0.4)
                        ok = self.dev_mgr.inject_text(val)
                    else:
                        ok = self.executor.tap(req.control_locator, timeout_sec=2.0)
                        if self.dev_mgr:
                            ok = self.dev_mgr.inject_text(val)
                else:
                    ok = self.executor.type_text(req.control_locator, val, clear_first=True)
                acted = acted or ok
                if self.step_delay:
                    time.sleep(0.3)

        if acted:
            # Look for primary submit button on login/auth/OTP screens
            submit_candidates = [
                c for c in node.controls
                if c.clickable and any(
                    k in c.label().lower()
                    for k in ("continue", "verify", "submit", "login", "log in", "sign in", "next", "confirm", "proceed")
                )
            ]
            if submit_candidates:
                self.executor.tap(submit_candidates[0].best_locator(), timeout_sec=0.5 if self.is_mock else 3.0)
                # Wait for async auth/API response to transition off current screen
                if self.step_delay:
                    deadline = time.time() + 5.0
                    while time.time() < deadline:
                        time.sleep(0.6)
                        try:
                            next_xml = self.driver.page_source
                            next_ctrls = SelfLocator.extract_controls_from_xml(next_xml, "TMP", self.package_name)
                            if self.compute_fingerprint(next_ctrls, self.package_name) != node.fingerprint:
                                break
                        except Exception:
                            break
        return acted

    def _record_edge(self, from_sid: str, to_sid: str, ctrl: UIControl, action_type: str = "tap") -> None:
        if from_sid == to_sid:
            return
        loc = ctrl.best_locator()
        key = (from_sid, to_sid, loc)
        if key not in self.edge_keys:
            self.edge_keys.add(key)
            self.edges.append(
                NavigationEdge(
                    from_screen=from_sid,
                    to_screen=to_sid,
                    trigger_locator=loc,
                    trigger_label=ctrl.label(),
                    action_type=action_type,
                )
            )

    @staticmethod
    def _is_target_or_permission_xml(xml: str, target_package: str) -> bool:
        if not xml:
            return False
        if f'package="{target_package}"' in xml:
            return True
        if "permissioncontroller" in xml or "packageinstaller" in xml:
            return True
        return False
    def _ensure_in_target_app(self, launch_activity: str) -> None:
        try:
            curr_pkg = self.driver.current_package
            if curr_pkg and curr_pkg != self.package_name and "permissioncontroller" not in curr_pkg:
                if self.dev_mgr and self.dev_mgr.is_connected():
                    self.dev_mgr.launch_app(self.package_name, activity=launch_activity or None)
                    time.sleep(1.5)
        except Exception:
            pass

    def _collect_all_controls_with_scroll(self, node: ScreenNode, max_scrolls: int = 2) -> List[Tuple[UIControl, bool]]:
        """
        Returns list of (UIControl, needs_scroll) across initial viewport and scrolled viewports,
        filtering out Back/Close navigation buttons so sibling feature controls are explored first.
        """
        results: List[Tuple[UIControl, bool]] = []
        seen_locs: Set[str] = set()
        skip_labels = {"back", "close", "cancel", "dismiss", "navigate up"}

        def _is_feature_target(c: UIControl) -> bool:
            if not (c.clickable and not c.editable and not c.is_destructive and c.enabled):
                return False
            lbl_low = c.label().lower()
            rid_low = c.resource_id.lower()
            if lbl_low in skip_labels or "backdrop" in rid_low or rid_low in ("back", "close", "cancel"):
                return False
            return True

        for c in node.controls:
            if _is_feature_target(c):
                loc = c.best_locator()
                if loc not in seen_locs:
                    seen_locs.add(loc)
                    results.append((c, False))

        has_scroll = any(c.scrollable for c in node.controls)
        if not has_scroll or self.is_mock or self.max_screens <= 5:
            return results

        scroll_steps = 0
        existing_c_locs = {c.best_locator() for c in node.controls}
        for _ in range(max_scrolls):
            self.executor.scroll_down()
            scroll_steps += 1
            if self.step_delay:
                time.sleep(0.4)
            scrolled_xml = self._safe_page_source()
            if not self._is_target_or_permission_xml(scrolled_xml, self.package_name):
                break
            scrolled_ctrls = SelfLocator.extract_controls_from_xml(
                scrolled_xml, screen_id=node.screen_id, target_package=self.package_name
            )
            new_found = 0
            for sc in scrolled_ctrls:
                loc = sc.best_locator()
                if loc not in existing_c_locs:
                    existing_c_locs.add(loc)
                    node.controls.append(sc)
                    node.element_count = len(node.controls)
                    node.interactive_count = sum(1 for x in node.controls if x.clickable or x.editable or x.checkable)
                    self.locator.register_fallback(loc, sc.center)
                if _is_feature_target(sc) and loc not in seen_locs:
                    seen_locs.add(loc)
                    results.append((sc, True))
                    new_found += 1
            if new_found == 0:
                break

        for _ in range(scroll_steps):
            self.executor.scroll_up()
            if self.step_delay:
                time.sleep(0.35)

        def _nav_priority(item: Tuple[UIControl, bool]) -> Tuple[int, int]:
            c, scrolled = item
            rid = c.resource_id.lower()
            lbl = c.label().lower()
            if rid.startswith("tab-") or rid.startswith("nav-") or c.semantic_role == "tab":
                return (0, 1 if scrolled else 0)
            if any(k in lbl or k in rid for k in ("voice", "say the entry", "record", "mic")):
                return (2, 1 if scrolled else 0)
            return (1, 1 if scrolled else 0)

        results.sort(key=_nav_priority)
        return results

    def _return_to_screen(self, target_sid: str, root_id: str, launch_act: str, use_mock_walk: bool) -> bool:
        """Restores target_sid gently: in-app back/tab, shortest graph hop, then single back press."""
        from .navigation_planner import NavigationPlanner

        target_node = self.screens_by_id.get(target_sid)
        target_name_low = (target_node.screen_name if target_node else "").lower()

        # 1. Check current screen & unlock gate if active
        for _ in range(4):
            cur_xml = self._safe_page_source()
            if not self._is_target_or_permission_xml(cur_xml, self.package_name):
                if not use_mock_walk:
                    self._ensure_in_target_app(launch_act)
                    cur_xml = self._safe_page_source()
                else:
                    return False
            if self._is_target_or_permission_xml(cur_xml, self.package_name):
                cur_node = self._register_screen(cur_xml, activity_name=launch_act)
                if cur_node.screen_id == target_sid:
                    return True
                if self._handle_gate_if_needed(cur_node, cur_xml):
                    continue
                # Try shortest graph hop from current screen to target_sid BEFORE risking press_back exit
                tmp_model = AppModel(
                    package_name=self.package_name,
                    root_screen_id=root_id,
                    screens=self.screens_by_id,
                    edges=self.edges,
                )
                path = NavigationPlanner(tmp_model).find_path(cur_node.screen_id, target_sid)
                if path:
                    for edge in path:
                        if edge.action_type == "scroll_tap":
                            self.executor.scroll_down()
                        self.executor.tap(edge.trigger_locator, timeout_sec=0.5 if self.is_mock else 2.0)
                        if self.step_delay:
                            time.sleep(self.step_delay * 0.5)
                    after_xml = self._safe_page_source()
                    if self._is_target_or_permission_xml(after_xml, self.package_name):
                        if self._register_screen(after_xml, activity_name=launch_act).screen_id == target_sid:
                            return True

                # Try visible bottom tab matching target screen before pressing system Back
                for c in cur_node.controls:
                    if not c.clickable:
                        continue
                    rid_low = c.resource_id.lower()
                    lbl_low = c.label().lower()
                    if (rid_low.startswith("tab-") or "tab" in rid_low) and lbl_low and lbl_low in target_name_low:
                        self.executor.tap(c.best_locator(), timeout_sec=0.5 if self.is_mock else 2.0)
                        if self.step_delay:
                            time.sleep(self.step_delay * 0.5)
                        break
                else:
                    # Prefer explicit in-app discard/cancel/back/close control over Android system back
                    in_app_nav = None
                    for c in cur_node.controls:
                        if not c.clickable:
                            continue
                        lbl_low = c.label().lower()
                        rid_low = c.resource_id.lower()
                        if "backdrop" in rid_low:
                            continue
                        if lbl_low in {"discard", "cancel", "back", "navigate up", "close"} or rid_low in {
                            "back",
                            "close",
                            "btn-back",
                            "header-back",
                            "cancel",
                            "discard",
                        }:
                            in_app_nav = c
                            break
                    if in_app_nav is not None:
                        self.executor.tap(in_app_nav.best_locator(), timeout_sec=0.5 if self.is_mock else 2.0)
                    else:
                        if cur_node.screen_id == root_id:
                            return False
                        self.executor.press_back()
                    if self.step_delay:
                        time.sleep(self.step_delay * 0.6)
        return False

    def explore(self, use_mock_walk: bool = False) -> AppModel:
        """
        Explores the target package autonomously using bounded BFS + interactive gate resolution.
        """
        launch_act, dev_info = self._init_session()
        if self.step_delay:
            time.sleep(self.step_delay)

        # Resolve initial gates (permissions / onboarding / auth / confirm / OTP / PIN)
        prev_gate_node: Optional[ScreenNode] = None
        for _ in range(10):
            xml = self._safe_page_source()
            if not self._is_target_or_permission_xml(xml, self.package_name):
                if not use_mock_walk:
                    self._ensure_in_target_app(launch_act)
                    xml = self._safe_page_source()
            node = self._register_screen(xml, activity_name=launch_act)
            if prev_gate_node and prev_gate_node.screen_id != node.screen_id:
                gate_ctls = [c for c in prev_gate_node.controls if c.clickable and not c.editable]
                if gate_ctls:
                    self._record_edge(prev_gate_node.screen_id, node.screen_id, gate_ctls[-1], "auth_submit")
            prev_gate_node = node
            if not self._handle_gate_if_needed(node, xml):
                break
            if self.step_delay:
                time.sleep(self.step_delay)

        xml = self._safe_page_source()
        root_node = self._register_screen(xml, activity_name=launch_act)
        root_id = root_node.screen_id

        # Bounded DFS/BFS traversal from current root
        explored_controls: Set[Tuple[str, str]] = set()
        queue: deque = deque([(root_node.screen_id, 0)])
        visited_for_expansion: Set[str] = set()

        while queue and len(self.screens_by_id) < self.max_screens:
            curr_sid, depth = queue.popleft()
            if curr_sid in visited_for_expansion or depth >= self.max_depth:
                continue
            visited_for_expansion.add(curr_sid)
            curr_node = self.screens_by_id[curr_sid]

            # Discover all safe clickable navigation targets across initial & scrolled viewports
            clickable_pairs = self._collect_all_controls_with_scroll(curr_node, max_scrolls=2)

            for ctrl, needs_scroll in clickable_pairs[:35]:
                if len(self.screens_by_id) >= self.max_screens:
                    break
                key = (curr_sid, ctrl.best_locator())
                if key in explored_controls:
                    continue
                explored_controls.add(key)

                # Make sure we are currently on curr_sid (if unrecoverable, break cleanly to next queued screen)
                if not use_mock_walk:
                    self._ensure_in_target_app(launch_act)
                cur_xml = self._safe_page_source()
                if not self._is_target_or_permission_xml(cur_xml, self.package_name):
                    if not self._return_to_screen(curr_sid, root_id, launch_act, use_mock_walk):
                        break
                else:
                    live_node = self._register_screen(cur_xml, activity_name=launch_act)
                    if live_node.screen_id not in visited_for_expansion:
                        queue.append((live_node.screen_id, depth))
                    if live_node.screen_id != curr_sid:
                        if not self._return_to_screen(curr_sid, root_id, launch_act, use_mock_walk):
                            break

                if needs_scroll:
                    for _ in range(2):
                        if self.locator.exists(ctrl.best_locator(), timeout_sec=0.8):
                            break
                        self.executor.scroll_down()

                tapped = self.executor.tap(ctrl.best_locator(), timeout_sec=0.5 if self.is_mock else 2.5)
                if not tapped:
                    continue
                if self.step_delay:
                    time.sleep(self.step_delay)

                new_xml = self._safe_page_source()
                if not self._is_target_or_permission_xml(new_xml, self.package_name):
                    # Tapping control exited the app (e.g. 'back' on root screen); relaunch without registering launcher
                    if not use_mock_walk:
                        self._ensure_in_target_app(launch_act)
                    else:
                        self.executor.press_back()
                    continue

                new_node = self._register_screen(new_xml, activity_name=launch_act)

                # Handle permission or auth gate triggered after click
                if self._handle_gate_if_needed(new_node, new_xml):
                    if self.step_delay:
                        time.sleep(self.step_delay)
                    new_node = self._register_screen(self._safe_page_source(), activity_name=launch_act)

                if new_node.screen_id != curr_sid:
                    edge_type = "scroll_tap" if needs_scroll else "tap"
                    self._record_edge(curr_sid, new_node.screen_id, ctrl, edge_type)
                    if new_node.screen_id not in visited_for_expansion:
                        queue.append((new_node.screen_id, depth + 1))

                    # Return cleanly back to curr_sid to explore remaining sibling buttons
                    self._return_to_screen(curr_sid, root_id, launch_act, use_mock_walk)

        model = AppModel(
            package_name=self.package_name,
            app_name=self.package_name.split(".")[-1].title(),
            launch_activity=launch_act,
            device_info=dev_info,
            root_screen_id=root_id,
            screens=self.screens_by_id,
            edges=self.edges,
            user_inputs_detected=self.detected_input_logs,
            exploration_timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
            exploration_stats={
                "total_screens": len(self.screens_by_id),
                "total_edges": len(self.edges),
                "total_controls": sum(s.element_count for s in self.screens_by_id.values()),
                "total_interactive_controls": sum(s.interactive_count for s in self.screens_by_id.values()),
                "ai_backend": self.ai.active_backend(),
                "collected_inputs_redacted": self.collector.get_redacted_summary(),
            },
        )

        model_path = self.evidence_dir / "discovery_model.json"
        model_path.write_text(json.dumps(model.to_dict(), indent=2), encoding="utf-8")
        return model
