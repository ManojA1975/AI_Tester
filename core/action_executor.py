# -*- coding: utf-8 -*-
"""
core/action_executor.py
Universal resilient action execution engine supporting taps, text input,
custom numeric keypads, OS permission dialogs, scrolling, and modal dismissal.
"""

import time
from typing import Callable, List, Optional
from appium.webdriver.common.appiumby import AppiumBy


class ActionExecutor:
    def __init__(self, driver, self_locator, device_manager=None):
        self.driver = driver
        self.locator = self_locator
        self.dev_mgr = device_manager

    def tap(self, target_identifier: str, timeout_sec: float = 5.0) -> bool:
        return self.locator.click_with_fallback(target_identifier, timeout_sec=timeout_sec)

    def type_text(self, target_identifier: str, text: str, clear_first: bool = True) -> bool:
        elem = self.locator.find(target_identifier, timeout_sec=4.0)
        if elem:
            try:
                elem.click()
                time.sleep(0.25)
                if clear_first:
                    try:
                        elem.clear()
                    except Exception:
                        pass
                elem.send_keys(text)
                return True
            except Exception:
                pass

        if self.dev_mgr and self.locator.click_with_fallback(target_identifier, timeout_sec=3.0):
            time.sleep(0.25)
            if clear_first:
                self.dev_mgr.clear_input_field()
            return self.dev_mgr.inject_text(text)
        return False

    def tap_keypad_sequence(self, digits: str, delay_sec: float = 0.35) -> bool:
        """
        Universally enters a numeric PIN or OTP sequence across custom in-app keypads.
        Builds a one-shot digit coordinate map from the live XML hierarchy so digits 0-9
        are tapped deterministically without slow multi-strategy XPath queries or false
        substring matches on headers/phone numbers.
        """
        import xml.etree.ElementTree as ET

        digit_coords = {}
        try:
            xml = self.driver.page_source
            root = ET.fromstring(xml)
            for node in root.iter():
                rid = (node.attrib.get("resource-id") or "").strip()
                txt = (node.attrib.get("text") or "").strip()
                cd = (node.attrib.get("content-desc") or "").strip()
                bounds = node.attrib.get("bounds") or ""
                d_key = ""
                if rid.startswith("key-") and len(rid) == 5 and rid[4] in "0123456789":
                    d_key = rid[4]
                elif txt in set("0123456789"):
                    d_key = txt
                elif cd in set("0123456789"):
                    d_key = cd
                if d_key and bounds:
                    cx, cy = self.locator.center_from_bounds(bounds)
                    if cx > 0 and cy > 0:
                        digit_coords[d_key] = (cx, cy)
        except Exception:
            pass

        for digit in digits:
            if digit in digit_coords and self.dev_mgr:
                cx, cy = digit_coords[digit]
                if not self.dev_mgr.tap_coordinates(cx, cy):
                    return False
                time.sleep(delay_sec)
                continue

            clicked = False
            for by, expr in [
                (AppiumBy.XPATH, f"//*[@resource-id='key-{digit}' or @text='{digit}' or @content-desc='{digit}']"),
            ]:
                try:
                    elems = self.driver.find_elements(by, expr)
                    if elems:
                        elems[0].click()
                        clicked = True
                        break
                except Exception:
                    pass
            if not clicked:
                return False
            time.sleep(delay_sec)
        return True

    def handle_os_permission_dialog(self, allow: bool = True) -> bool:
        """Handles Android system permission popups universally across Android 10-15."""
        allow_ids = [
            "com.android.permissioncontroller:id/permission_allow_foreground_only_button",
            "com.android.permissioncontroller:id/permission_allow_one_time_button",
            "com.android.permissioncontroller:id/permission_allow_button",
            "com.android.packageinstaller:id/permission_allow_button",
            "While using the app",
            "Allow",
        ]
        deny_ids = [
            "com.android.permissioncontroller:id/permission_deny_button",
            "com.android.permissioncontroller:id/permission_deny_and_dont_ask_again_button",
            "Don't allow",
            "Deny",
        ]
        targets = allow_ids if allow else deny_ids
        for target in targets:
            elem = self.locator.find(target, timeout_sec=0.8, retry_attempts=1)
            if elem:
                try:
                    elem.click()
                    time.sleep(0.6)
                    return True
                except Exception:
                    pass
        return False

    def scroll_down(self, duration_ms: int = 500) -> bool:
        try:
            size = self.driver.get_window_size()
            width, height = size["width"], size["height"]
            self.driver.swipe(width // 2, int(height * 0.75), width // 2, int(height * 0.25), duration_ms)
            time.sleep(0.5)
            return True
        except Exception:
            if self.dev_mgr:
                info = self.dev_mgr.get_device_info()
                w, h = info.get("screen_width", 720), info.get("screen_height", 1600)
                ok = self.dev_mgr.swipe(w // 2, int(h * 0.75), w // 2, int(h * 0.25), duration_ms)
                time.sleep(0.5)
                return ok
        return False

    def scroll_up(self, duration_ms: int = 500) -> bool:
        try:
            size = self.driver.get_window_size()
            width, height = size["width"], size["height"]
            self.driver.swipe(width // 2, int(height * 0.25), width // 2, int(height * 0.75), duration_ms)
            time.sleep(0.5)
            return True
        except Exception:
            if self.dev_mgr:
                info = self.dev_mgr.get_device_info()
                w, h = info.get("screen_width", 720), info.get("screen_height", 1600)
                ok = self.dev_mgr.swipe(w // 2, int(h * 0.25), w // 2, int(h * 0.75), duration_ms)
                time.sleep(0.5)
                return ok
        return False

    def press_back(self) -> bool:
        if self.dev_mgr:
            ok = self.dev_mgr.press_back()
            time.sleep(0.6)
            return ok
        try:
            self.driver.back()
            if hasattr(self.driver, "session_id"):
                time.sleep(0.6)
            return True
        except Exception:
            return False

    def dismiss_modal(self) -> bool:
        for close_label in ("close", "cancel", "dismiss", "close-button", "Navigate up"):
            btn = self.locator.find(close_label, timeout_sec=0.8, retry_attempts=1)
            if btn:
                try:
                    btn.click()
                    time.sleep(0.5)
                    return True
                except Exception:
                    pass
        return self.press_back()

    def wait_for_ui_stable(self, poll_sec: float = 0.5, timeout_sec: float = 4.0) -> str:
        """Waits until consecutive page_source snapshots stabilize (or timeout)."""
        prev = ""
        start = time.time()
        while time.time() - start < timeout_sec:
            try:
                curr = self.driver.page_source
                if prev and curr == prev:
                    return curr
                prev = curr
            except Exception:
                pass
            time.sleep(poll_sec)
        return prev

    def wait_until(self, condition_fn: Callable[[], bool], timeout_sec: float = 10.0, poll_sec: float = 0.5) -> bool:
        start = time.time()
        while time.time() - start < timeout_sec:
            try:
                if condition_fn():
                    return True
            except Exception:
                pass
            time.sleep(poll_sec)
        return False
