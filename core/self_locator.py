# -*- coding: utf-8 -*-
"""
core/self_locator.py
Universal Heuristic Self-Healing Locator Engine (Dynamic-First, Learned-Bounds-Fallback).
Works across ANY Android app (Native, React Native, Flutter, Kotlin Compose, Hybrid WebView)
without hardcoded app selectors.
"""

import re
import time
import xml.etree.ElementTree as ET
from typing import List, Optional, Tuple, Dict, Any
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.remote.webelement import WebElement
from selenium.common.exceptions import StaleElementReferenceException

from .models import UIControl

DESTRUCTIVE_HINTS = (
    "delete account", "close account", "deactivate", "wipe", "factory reset",
    "log out", "logout", "sign out", "pay now", "confirm payment", "send money",
    "transfer money", "place order", "checkout", "purchase", "buy now",
    "reset pin", "change pin", "change password", "remove device", "revoke",
)


class SelfLocator:
    def __init__(self, driver=None, device_manager=None):
        self.driver = driver
        self.dev_mgr = device_manager
        # Learned coordinate cache populated dynamically during runtime exploration:
        # { locator_key: (center_x, center_y) }
        self.learned_fallbacks: Dict[str, Tuple[int, int]] = {}

    @staticmethod
    def parse_bounds(bounds_str: str) -> Tuple[int, int, int, int]:
        """Parses '[x1,y1][x2,y2]' into (x1, y1, x2, y2)."""
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds_str or "")
        if not m:
            return (0, 0, 0, 0)
        return int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))

    @classmethod
    def center_from_bounds(cls, bounds_str: str) -> Tuple[int, int]:
        x1, y1, x2, y2 = cls.parse_bounds(bounds_str)
        if x2 <= x1 or y2 <= y1:
            return (0, 0)
        return ((x1 + x2) // 2, (y1 + y2) // 2)

    def register_fallback(self, identifier: str, bounds_or_center: Any) -> None:
        """Registers a learned coordinate fallback from live XML inspection."""
        if not identifier:
            return
        if isinstance(bounds_or_center, str):
            cx, cy = self.center_from_bounds(bounds_or_center)
        elif isinstance(bounds_or_center, (tuple, list)) and len(bounds_or_center) == 2:
            cx, cy = int(bounds_or_center[0]), int(bounds_or_center[1])
        else:
            return
        if cx > 0 and cy > 0:
            self.learned_fallbacks[identifier] = (cx, cy)

    @classmethod
    def extract_controls_from_xml(
        cls,
        xml_source: str,
        screen_id: str = "SCR-UNKNOWN",
        target_package: Optional[str] = None,
    ) -> List[UIControl]:
        """
        Parses an Android UIAutomator XML dump into normalized UIControl objects,
        propagating child text labels up to clickable parent containers (common in React Native / Compose).
        """
        controls: List[UIControl] = []
        try:
            root = ET.fromstring(xml_source)
        except Exception:
            return controls

        parent_map = {child: parent for parent in root.iter() for child in parent}
        idx = 1

        for node in root.iter():
            attrib = node.attrib
            pkg = attrib.get("package", "")
            if target_package and pkg and pkg != target_package and "permissioncontroller" not in pkg and "packageinstaller" not in pkg:
                # Skip SystemUI navigation bars or notifications unless permission dialog
                if pkg == "com.android.systemui":
                    continue

            rid = attrib.get("resource-id", "") or ""
            cd = attrib.get("content-desc", "") or ""
            text = attrib.get("text", "") or ""
            hint = attrib.get("hint", "") or ""
            cls_name = attrib.get("class", "") or node.tag
            bounds = attrib.get("bounds", "") or ""
            clickable = attrib.get("clickable", "false") == "true"
            scrollable = attrib.get("scrollable", "false") == "true"
            checkable = attrib.get("checkable", "false") == "true"
            password = attrib.get("password", "false") == "true"
            enabled = attrib.get("enabled", "true") == "true"
            editable = ("EditText" in cls_name) or (
                attrib.get("focusable", "false") == "true"
                and "Button" not in cls_name
                and any(k in rid.lower() for k in ("input", "field", "textbox"))
            )

            x1, y1, x2, y2 = cls.parse_bounds(bounds)
            width = max(0, x2 - x1)
            height = max(0, y2 - y1)
            cx, cy = ((x1 + x2) // 2, (y1 + y2) // 2) if (width > 0 and height > 0) else (0, 0)

            # Aggregate child texts when a clickable button wraps TextViews (React Native / Compose pattern)
            agg_text = text.strip()
            if clickable and not agg_text:
                child_texts = [
                    (ch.attrib.get("text") or ch.attrib.get("content-desc") or "").strip()
                    for ch in node.iter()
                    if ch is not node and (ch.attrib.get("text") or ch.attrib.get("content-desc"))
                ]
                # Filter out icon font glyphs (private-use unicode range)
                clean_texts = [t for t in child_texts if t and not (len(t) == 1 and ord(t) >= 0xE000)]
                if clean_texts:
                    agg_text = " ".join(clean_texts[:2])

            # Determine semantic role
            if editable:
                role = "input"
            elif checkable or any(k in cls_name for k in ("Switch", "CheckBox", "RadioButton", "Toggle")):
                role = "toggle"
            elif scrollable:
                role = "scrollable"
            elif clickable or "Button" in cls_name:
                role = "button"
            elif "ImageView" in cls_name:
                role = "image"
            elif "TextView" in cls_name and agg_text:
                role = "text"
            else:
                role = "container"

            # Keep meaningful controls: interactive elements, inputs, toggles, scrollables, or labeled texts
            is_meaningful = clickable or editable or checkable or scrollable or bool(rid or cd or agg_text or hint)
            if not is_meaningful or width == 0 or height == 0:
                continue

            combined_label = f"{agg_text} {cd} {hint} {rid}".lower()
            is_destructive = any(kw in combined_label for kw in DESTRUCTIVE_HINTS)
            dest_reason = next((kw for kw in DESTRUCTIVE_HINTS if kw in combined_label), "")

            ctrl_id = f"{screen_id}-CTL-{idx:03d}"
            idx += 1

            controls.append(
                UIControl(
                    control_id=ctrl_id,
                    screen_id=screen_id,
                    resource_id=rid,
                    content_desc=cd,
                    text=agg_text,
                    hint=hint,
                    class_name=cls_name,
                    bounds=bounds,
                    center=(cx, cy),
                    width=width,
                    height=height,
                    clickable=clickable,
                    editable=editable,
                    scrollable=scrollable,
                    checkable=checkable,
                    password=password,
                    enabled=enabled,
                    semantic_role=role,
                    is_destructive=is_destructive,
                    destructive_reason=dest_reason,
                )
            )

        return controls

    def find(self, target_identifier: str, timeout_sec: float = 6.0, retry_attempts: int = 2) -> Optional[WebElement]:
        """Locates an element on live device using progressive dynamic strategies."""
        if not self.driver or not target_identifier:
            return None

        safe_ident = target_identifier.replace("'", "\\'")
        short_id = target_identifier.split("/")[-1]
        start_time = time.time()

        while time.time() - start_time < timeout_sec:
            for attempt in range(retry_attempts):
                strategies = [
                    (AppiumBy.ACCESSIBILITY_ID, target_identifier),
                    (AppiumBy.ID, target_identifier),
                    (AppiumBy.XPATH, f"//*[@resource-id='{safe_ident}' or @content-desc='{safe_ident}' or @text='{safe_ident}']"),
                    (AppiumBy.XPATH, f"//*[contains(@resource-id, '{short_id}') or contains(@content-desc, '{safe_ident}') or contains(@text, '{safe_ident}')]"),
                    (AppiumBy.XPATH, f"//*[contains(translate(@text, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{target_identifier.lower()}')]"),
                ]
                for by, value in strategies:
                    try:
                        elems = self.driver.find_elements(by, value)
                        for el in elems:
                            if el.is_displayed():
                                return el
                    except Exception:
                        pass

                if attempt == 0 and self.dev_mgr:
                    self.dev_mgr.dismiss_keyboard()
                    time.sleep(0.25)

            time.sleep(0.4)
        return None

    def click_with_fallback(self, target_identifier: str, timeout_sec: float = 5.0) -> bool:
        """Clicks element dynamically; falls back to live-XML bounds or learned coordinates."""
        elem = self.find(target_identifier, timeout_sec=timeout_sec)
        if elem:
            try:
                elem.click()
                return True
            except StaleElementReferenceException:
                time.sleep(0.25)
                elem = self.find(target_identifier, timeout_sec=2.0)
                if elem:
                    elem.click()
                    return True
            except Exception:
                pass

        # Dynamic live-XML bounds lookup before static cache
        if self.driver and self.dev_mgr:
            try:
                match = self.find_in_hierarchy(self.driver.page_source, target_identifier)
                if match and match.get("bounds"):
                    cx, cy = self.center_from_bounds(match["bounds"])
                    if cx > 0 and cy > 0:
                        self.register_fallback(target_identifier, (cx, cy))
                        return self.dev_mgr.tap_coordinates(cx, cy)
            except Exception:
                pass

        if target_identifier in self.learned_fallbacks and self.dev_mgr:
            x, y = self.learned_fallbacks[target_identifier]
            return self.dev_mgr.tap_coordinates(x, y)

        return False

    def get_text(self, target_identifier: str, timeout_sec: float = 5.0) -> Optional[str]:
        elem = self.find(target_identifier, timeout_sec=timeout_sec)
        if elem:
            return elem.text or elem.get_attribute("content-desc") or elem.get_attribute("text")
        return None

    def exists(self, target_identifier: str, timeout_sec: float = 3.0) -> bool:
        return self.find(target_identifier, timeout_sec=timeout_sec) is not None

    def find_in_hierarchy(self, xml_source: str, target_identifier: str) -> Optional[Dict[str, Any]]:
        """Offline & live XML hierarchy search resolving IDs, content-descs, texts, or learned bounds."""
        try:
            root = ET.fromstring(xml_source)
        except Exception:
            return None

        target_low = target_identifier.lower()
        for elem in root.iter():
            res_id = elem.attrib.get("resource-id", "")
            desc = elem.attrib.get("content-desc", "")
            text = elem.attrib.get("text", "")
            hint = elem.attrib.get("hint", "")
            cls = elem.attrib.get("class", "")
            bounds = elem.attrib.get("bounds", "")

            if (
                target_identifier == res_id
                or target_identifier == desc
                or target_identifier == text
                or (res_id and target_low in res_id.lower())
                or (desc and target_low in desc.lower())
                or (text and target_low in text.lower())
                or (hint and target_low in hint.lower())
            ):
                return {
                    "tag": elem.tag,
                    "resource_id": res_id,
                    "content_desc": desc,
                    "text": text,
                    "hint": hint,
                    "class": cls,
                    "bounds": bounds,
                    "strategy": "dynamic_match",
                }

        if target_identifier in self.learned_fallbacks:
            x, y = self.learned_fallbacks[target_identifier]
            return {
                "tag": "fallback_coordinate",
                "resource_id": target_identifier,
                "content_desc": "",
                "text": "",
                "class": "coordinate",
                "bounds": f"[{x},{y}][{x+1},{y+1}]",
                "strategy": "learned_coordinate_fallback",
            }
        return None
