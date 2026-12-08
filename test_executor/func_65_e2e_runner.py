"""Live E2E Functional + Real App UI Verification runner for the 65 Kuboo AI Chat cases.

Golden Rule: Every actionable/data-backed test case (TC-001..TC-028, TC-050..TC-057,
TC-062, TC-065) is verified immediately against the REAL target screen in com.kubynapp
AFTER the AI chat reply and BEFORE any later mutating/delete test case runs.
"""
from __future__ import annotations

import json
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from appium.webdriver.common.appiumby import AppiumBy
from test_executor.func_65_runner import Func65Runner


def extract_ui_texts(xml_str: str) -> List[str]:
    """Extract readable text and content-desc strings (ignoring icon PUA glyphs)."""
    if not xml_str:
        return []
    try:
        root = ET.fromstring(xml_str)
    except Exception:
        return []
    out: List[str] = []
    seen = set()
    for el in root.iter():
        for attr in ("text", "content-desc"):
            val = (el.attrib.get(attr) or "").strip()
            if not val:
                continue
            if len(val) == 1 and ord(val) >= 0xE000:
                continue
            if all(ord(c) >= 0xE000 for c in val):
                continue
            if val not in seen:
                seen.add(val)
                out.append(val)
    return out


class Func65E2ERunner(Func65Runner):
    def __init__(self, package_name: str = "com.kubynapp", serial: str = "8e1c801", pin: str = "123123") -> None:
        super().__init__(package_name=package_name, serial=serial, pin=pin)
        try:
            self.driver.implicitly_wait(0)
        except Exception:
            pass
        self.verify_png_dir = self.evidence_dir / "verify_png"
        self.verify_xml_dir = self.evidence_dir / "verify_xml"
        self.verify_png_dir.mkdir(parents=True, exist_ok=True)
        self.verify_xml_dir.mkdir(parents=True, exist_ok=True)

    def _tap_id_fast(self, res_id: str, timeout: float = 0.0) -> bool:
        """Override with StaleElementReferenceException retry."""
        for attempt in range(3):
            els = self._find_xpath(f"//*[@resource-id='{res_id}' or @resource-id='{self.package_name}:id/{res_id}']")
            if els:
                try:
                    els[0].click()
                    return True
                except Exception:
                    time.sleep(0.35)
                    continue
            if timeout > 0 and attempt == 0:
                time.sleep(min(timeout, 0.5))
            else:
                break
        return False

    def _enter_prompt_text(self, prompt: str) -> None:
        xp = "//*[@resource-id='kuboo-input' or @resource-id='com.kubynapp:id/kuboo-input']"
        for attempt in range(4):
            try:
                els = self._find_xpath(xp)
                el = els[0] if els else self.loc.find("kuboo-input", timeout_sec=4.0)
                el.click()
                time.sleep(0.35)
                # Re-acquire EditText after keyboard focus re-render to avoid StaleObjectException
                els2 = self._find_xpath(xp)
                el2 = els2[0] if els2 else self.loc.find("kuboo-input", timeout_sec=4.0)
                try:
                    el2.clear()
                except Exception:
                    pass
                if any(ord(ch) > 127 for ch in prompt):
                    try:
                        self.driver.set_clipboard_text(prompt)
                        self.driver.press_keycode(279)
                        time.sleep(0.3)
                        els3 = self._find_xpath(xp)
                        txt_now = (els3[0].text or "") if els3 else ""
                        if txt_now.strip() and "Ask Kuboo" not in txt_now:
                            return
                    except Exception:
                        pass
                els3 = self._find_xpath(xp)
                el3 = els3[0] if els3 else self.loc.find("kuboo-input", timeout_sec=4.0)
                el3.send_keys(prompt)
                time.sleep(0.25)
                return
            except Exception as exc:
                if attempt == 3:
                    raise
                time.sleep(0.6)

    # ---------- Navigation Helpers ----------

    def _swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 340) -> None:
        try:
            self.driver.swipe(x1, y1, x2, y2, ms)
        except Exception:
            try:
                self.dev.shell("input keyevent 224")
                time.sleep(0.2)
                self.dev.shell(f"input swipe {x1} {y1} {x2} {y2} {ms}")
            except Exception:
                pass

    def _tap_xp(self, xpath: str, wait_sec: float = 1.4) -> bool:
        els = self._find_xpath(xpath)
        if els:
            try:
                els[0].click()
                time.sleep(wait_sec)
                return True
            except Exception:
                return False
        return False

    def _unlock_if_needed(self, xml_str: Optional[str] = None) -> None:
        xml = xml_str or self._safe_page_source()
        if "USB debugging is on" in xml or "com.android.systemui" in xml:
            try:
                self.driver.back()
                time.sleep(0.5)
                xml = self._safe_page_source()
            except Exception:
                pass
        if "key-1" in xml or "Forgot PIN" in xml or "Welcome back" in xml or "Enter PIN" in xml:
            try:
                self.ex.tap_keypad_sequence(self.pin)
                time.sleep(2.5)
            except Exception:
                pass

    def ensure_in_app_tabs(self) -> None:
        """Navigate back out of Kuboo or sub-pages until bottom tabs (tab-Home etc.) are visible."""
        try:
            self.dev.shell("input keyevent 224")
        except Exception:
            pass
        for _ in range(7):
            try:
                pkg = self.driver.current_package
            except Exception:
                pkg = ""
            if pkg != self.package_name:
                self.driver.activate_app(self.package_name)
                time.sleep(3.5)
                continue
            xml = self._safe_page_source()
            self._unlock_if_needed(xml)
            if self._find_xpath("//*[@resource-id='tab-Home']"):
                return
            if self._tap_xp("//*[@resource-id='back' or @content-desc='Back']", 1.0):
                continue
            try:
                self.driver.back()
                time.sleep(1.0)
            except Exception:
                time.sleep(1.0)

    def go_home_top(self) -> None:
        self.ensure_in_app_tabs()
        self._tap_xp("//*[@resource-id='tab-Home']", 1.4)
        # Scroll to top of Home
        for _ in range(3):
            if self._find_xpath("//*[@resource-id='home-balance-eye']"):
                break
            self._swipe(360, 620, 360, 1200, 320)
            time.sleep(0.45)

    def start_fresh_chat(self) -> None:
        """Start a clean Kuboo chat without risking back-out to Android launcher."""
        for _ in range(3):
            try:
                if self.driver.current_package != self.package_name:
                    self.driver.activate_app(self.package_name)
                    time.sleep(3.5)
            except Exception:
                pass
            xml = self._safe_page_source()
            self._unlock_if_needed(xml)
            if "kuboo-input" not in xml:
                self.go_home_top()
                self._tap_xp("//*[@resource-id='kuboo-buddy']", 1.6)
                self._tap_xp("//*[@resource-id='kuboo-ask']", 1.4)
                xml = self._safe_page_source()
            if "kuboo-input" in xml:
                # If already empty (no Regenerate / Edit buttons), no reset needed
                if "Regenerate" not in xml and 'content-desc="Edit"' not in xml:
                    return
                if self._tap_xp("//*[@resource-id='kuboo-new-chat']", 1.0):
                    return
                if self._tap_xp("//*[@resource-id='kuboo-history']", 1.0):
                    if self._tap_xp("//*[@resource-id='kuboo-new-chat' or contains(@content-desc,'New') or contains(@text,'New Chat') or contains(@text,'New chat')]", 1.0):
                        return
                # Final clean reset: exit 1 step to Home & re-open Kuboo
                self.go_home_top()
                self._tap_xp("//*[@resource-id='kuboo-buddy']", 1.6)
                self._tap_xp("//*[@resource-id='kuboo-ask']", 1.4)
                if "Regenerate" not in self._safe_page_source():
                    return
        super().start_fresh_chat()

    def go_to_kuboo_and_fresh(self) -> None:
        """Ensure we are in Kuboo AI chat with a clean fresh conversation."""
        self.start_fresh_chat()

    def _capture_verify(self, name: str, wait_sec: float = 0.4) -> Dict[str, Any]:
        if wait_sec > 0:
            time.sleep(wait_sec)
        xml = self._safe_page_source()
        png_path = self.verify_png_dir / f"{name}.png"
        xml_path = self.verify_xml_dir / f"{name}.xml"
        xml_path.write_text(xml, encoding="utf-8")
        try:
            self.driver.get_screenshot_as_file(str(png_path))
        except Exception:
            self.dev.capture_screenshot(png_path)
        return {
            "screen_name": name,
            "verify_png": str(png_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "verify_xml": str(xml_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "ui_texts": extract_ui_texts(xml),
        }

    # ---------- Target App Page Openers ----------

    def verify_home_recent_activity(self, tc_id: str) -> List[Dict[str, Any]]:
        self.go_home_top()
        for _ in range(4):
            xml = self._safe_page_source()
            if "Recent activity" in xml:
                # Scroll slightly once more so tx rows sit clearly in viewport
                if "tx-" not in xml:
                    self._swipe(360, 1200, 360, 520, 350)
                    time.sleep(0.6)
                break
            self._swipe(360, 1240, 360, 420, 360)
            time.sleep(0.6)
        return [self._capture_verify(f"verify_{tc_id}_recent_activity", 0.5)]

    def verify_home_top_balance(self, tc_id: str) -> List[Dict[str, Any]]:
        self.go_home_top()
        return [self._capture_verify(f"verify_{tc_id}_home_balance", 0.5)]

    def verify_analytics(self, tc_id: str) -> List[Dict[str, Any]]:
        self.ensure_in_app_tabs()
        self._tap_xp("//*[@resource-id='tab-Analytics']", 2.2)
        caps = [self._capture_verify(f"verify_{tc_id}_analytics_top", 0.5)]
        self._swipe(360, 1200, 360, 480, 360)
        caps.append(self._capture_verify(f"verify_{tc_id}_analytics_categories", 0.7))
        return caps

    def verify_history(self, tc_id: str) -> List[Dict[str, Any]]:
        self.ensure_in_app_tabs()
        self._tap_xp("//*[@resource-id='tab-History']", 2.8)
        for _ in range(3):
            if "Loading" not in self._safe_page_source():
                break
            time.sleep(1.0)
        caps = [self._capture_verify(f"verify_{tc_id}_history_top", 0.5)]
        self._swipe(360, 1200, 360, 480, 360)
        caps.append(self._capture_verify(f"verify_{tc_id}_history_list", 0.7))
        return caps

    def verify_goals_page(self, tc_id: str, needle: Optional[str] = None) -> List[Dict[str, Any]]:
        self.go_home_top()
        opened = False
        for _ in range(8):
            if self._tap_xp("//*[@resource-id='home-see-all-goals']", 2.0):
                if "My Goals" in self._safe_page_source() or "Saved across" in self._safe_page_source():
                    opened = True
                    break
            self._swipe(360, 1120, 360, 620, 340)
            time.sleep(0.55)
        if not opened:
            self._open_account_top()
            if self._tap_xp("//*[@resource-id='row-Finance hub']", 1.6):
                for _ in range(4):
                    if self._tap_xp("//*[contains(@content-desc,'Goals') or @text='Goals']", 1.8):
                        break
                    self._swipe(360, 1150, 360, 580, 350)
                    time.sleep(0.4)
        caps = [self._capture_verify(f"verify_{tc_id}_goals", 0.6)]
        if needle:
            self._swipe(360, 1220, 360, 520, 350)
            time.sleep(0.5)
            search_xp = "//*[@resource-id='search']"
            if self._find_xpath(search_xp):
                try:
                    el = self._find_xpath(search_xp)[0]
                    el.click()
                    time.sleep(0.3)
                    el2 = self._find_xpath(search_xp)[0]
                    el2.clear()
                    el3 = self._find_xpath(search_xp)[0]
                    el3.send_keys(needle)
                    time.sleep(0.8)
                    try:
                        if self.driver.is_keyboard_shown():
                            self.driver.hide_keyboard()
                            time.sleep(0.4)
                    except Exception:
                        pass
                except Exception:
                    pass
            c1 = self._capture_verify(f"verify_{tc_id}_goals_search", 0.6)
            caps.append(c1)
            # Scroll down up to 2 times so all matching goals (e.g. standalone 'Bike' below 4 'Bike Down Payment' items) are captured
            prev_texts = set(c1["ui_texts"])
            for s_idx in range(2, 4):
                self._swipe(360, 1220, 360, 520, 350)
                c_next = self._capture_verify(f"verify_{tc_id}_goals_search_{s_idx}", 0.55)
                if set(c_next["ui_texts"]) == prev_texts:
                    break
                caps.append(c_next)
                prev_texts = set(c_next["ui_texts"])
        elif "My Goals" in " ".join(caps[0]["ui_texts"]):
            self._swipe(360, 1220, 360, 460, 360)
            caps.append(self._capture_verify(f"verify_{tc_id}_goals_scroll", 0.7))
        return caps

    def _open_account_top(self) -> None:
        self.ensure_in_app_tabs()
        self._tap_xp("//*[@resource-id='tab-Account']", 1.3)
        for _ in range(3):
            if self._find_xpath("//*[@resource-id='row-More features']"):
                break
            try:
                self._swipe(360, 420, 360, 1280, 300)
                time.sleep(0.45)
            except Exception:
                break

    def verify_monthly_budget_page(self, tc_id: str) -> List[Dict[str, Any]]:
        self._open_account_top()
        self._tap_xp("//*[@resource-id='row-More features']", 1.5)
        self._tap_xp("//*[@resource-id='feature-budget']", 2.2)
        return [self._capture_verify(f"verify_{tc_id}_budget", 0.6)]

    def verify_event_budgets_page(self, tc_id: str, needle: Optional[str] = None) -> List[Dict[str, Any]]:
        self.go_home_top()
        opened = False
        for _ in range(6):
            if self._tap_xp("//*[@resource-id='home-more-festival']", 2.0):
                opened = True
                break
            self._swipe(360, 1120, 360, 620, 340)
            time.sleep(0.5)
        if not opened:
            self._open_account_top()
            self._tap_xp("//*[@resource-id='row-More features']", 1.5)
            self._tap_xp("//*[@resource-id='feature-festival']", 2.0)
        caps = [self._capture_verify(f"verify_{tc_id}_event_budgets", 0.6)]
        if needle and needle.lower() not in " ".join(caps[0]["ui_texts"]).lower():
            self._swipe(360, 1220, 360, 460, 360)
            caps.append(self._capture_verify(f"verify_{tc_id}_event_budgets_scroll", 0.7))
        return caps

    def verify_reminders_page(self, tc_id: str, needle: Optional[str] = None) -> List[Dict[str, Any]]:
        self.go_home_top()
        opened = False
        for _ in range(6):
            if self._tap_xp("//*[@resource-id='home-more-reminders']", 2.0):
                opened = True
                break
            self._swipe(360, 1120, 360, 620, 340)
            time.sleep(0.5)
        if not opened:
            self._open_account_top()
            self._tap_xp("//*[@resource-id='row-More features']", 1.5)
            self._tap_xp("//*[@resource-id='feature-reminders']", 2.0)
        caps = [self._capture_verify(f"verify_{tc_id}_reminders_upcoming", 0.6)]
        if needle and needle.lower() not in " ".join(caps[0]["ui_texts"]).lower():
            # Also check Paid / Skipped tabs in case reminder landed there
            if self._tap_xp("//*[@resource-id='seg-paid']", 1.2):
                caps.append(self._capture_verify(f"verify_{tc_id}_reminders_paid", 0.4))
            if self._tap_xp("//*[@resource-id='seg-skipped']", 1.2):
                caps.append(self._capture_verify(f"verify_{tc_id}_reminders_skipped", 0.4))
        return caps

    def verify_family_space_page(self, tc_id: str) -> List[Dict[str, Any]]:
        self.go_home_top()
        opened = False
        for _ in range(6):
            if self._tap_xp("//*[@resource-id='home-more-family']", 2.2):
                opened = True
                break
            self._swipe(360, 1120, 360, 620, 340)
            time.sleep(0.5)
        if not opened:
            self._open_account_top()
            self._tap_xp("//*[@resource-id='row-Finance hub']", 1.6)
            self._swipe(360, 1200, 360, 450, 360)
            self._tap_xp("//*[contains(@content-desc,'Family space') or @text='Family space']", 2.2)
        return [self._capture_verify(f"verify_{tc_id}_family_space", 0.6)]

    def verify_markets_page(self, tc_id: str, mode: str) -> List[Dict[str, Any]]:
        self.go_home_top()
        opened = False
        for _ in range(5):
            if self._tap_xp("//*[@resource-id='home-view-all-stocks']", 2.2):
                opened = True
                break
            self._swipe(360, 1120, 360, 620, 340)
            time.sleep(0.5)
        if not opened:
            return [self._capture_verify(f"verify_{tc_id}_home_stocks_fallback", 0.5)]

        if mode == "reliance":
            xp = "//*[@resource-id='search']"
            if self._find_xpath(xp):
                try:
                    el = self._find_xpath(xp)[0]
                    el.click()
                    time.sleep(0.3)
                    el2 = self._find_xpath(xp)[0]
                    el2.send_keys("RELIANCE")
                    time.sleep(1.8)
                    try:
                        if self.driver.is_keyboard_shown():
                            self.driver.hide_keyboard()
                            time.sleep(0.3)
                    except Exception:
                        pass
                except Exception:
                    pass
            return [self._capture_verify(f"verify_{tc_id}_stocks_reliance", 0.5)]
        if mode == "watchlist":
            self._tap_xp("//*[@resource-id='seg-watchlist']", 1.6)
            return [self._capture_verify(f"verify_{tc_id}_stocks_watchlist", 0.5)]
        # top stocks
        return [self._capture_verify(f"verify_{tc_id}_stocks_top", 0.5)]

    def verify_for_case(self, tc_id: str) -> List[Dict[str, Any]]:
        """Dispatch post-action real-app UI verification per test case."""
        if tc_id in {"TC-001", "TC-002", "TC-003", "TC-004", "TC-005"}:
            caps = self.verify_home_recent_activity(tc_id)
            if tc_id == "TC-005":
                caps.extend(self.verify_history(tc_id))
            return caps
        if tc_id == "TC-006":
            return self.verify_analytics(tc_id)
        if tc_id == "TC-007":
            caps = self.verify_home_top_balance(tc_id)
            caps.extend(self.verify_history(tc_id))
            return caps
        if tc_id in {"TC-008", "TC-009", "TC-010", "TC-011", "TC-012", "TC-052"}:
            needle = "Bike" if tc_id in {"TC-008", "TC-009", "TC-010", "TC-011", "TC-012"} else None
            return self.verify_goals_page(tc_id, needle=needle)
        if tc_id == "TC-065":
            return self.verify_goals_page(tc_id, needle="TripFund")
        if tc_id in {"TC-013", "TC-014", "TC-015", "TC-016", "TC-051", "TC-054"}:
            return self.verify_monthly_budget_page(tc_id)
        if tc_id in {"TC-017", "TC-018", "TC-019"}:
            return self.verify_event_budgets_page(tc_id, needle="Wedding")
        if tc_id in {"TC-020", "TC-021", "TC-022", "TC-023"}:
            return self.verify_reminders_page(tc_id, needle="rent")
        if tc_id in {"TC-024", "TC-025"}:
            return self.verify_family_space_page(tc_id)
        if tc_id == "TC-026":
            return self.verify_markets_page(tc_id, "reliance")
        if tc_id == "TC-027":
            return self.verify_markets_page(tc_id, "watchlist")
        if tc_id == "TC-028":
            return self.verify_markets_page(tc_id, "top")
        if tc_id in {"TC-050", "TC-053", "TC-055", "TC-056", "TC-057"}:
            return self.verify_home_recent_activity(tc_id)
        if tc_id == "TC-062":
            return self.verify_home_top_balance(tc_id)
        return []

    # ---------- Orchestration ----------

    def run_all_e2e(self, cases: List[Dict[str, Any]], out_json: Path) -> List[Dict[str, Any]]:
        existing: Dict[str, Dict[str, Any]] = {}
        if out_json.exists():
            try:
                for row in json.loads(out_json.read_text(encoding="utf-8")):
                    if row.get("tc_id") and row.get("actual_response"):
                        existing[row["tc_id"]] = row
            except Exception:
                pass

        out_json.parent.mkdir(parents=True, exist_ok=True)
        total = len(cases)

        # Step A: Ensure already-executed cases have real UI verification captured cleanly before later mutations
        shared_recent_caps: Optional[List[Dict[str, Any]]] = None
        for c in cases:
            tid = c["tc_id"]
            if tid in existing:
                needs_verify = not existing[tid].get("ui_verifications")
                # Fix TC-009 if it missed My Goals, and refresh TC-010 search scroll before TC-011 changes Bike target
                if tid == "TC-009" and not any("My Goals" in v.get("ui_texts", []) for v in existing[tid].get("ui_verifications", [])):
                    needs_verify = True
                if tid == "TC-010" and "TC-011" not in existing and not any("goals_search_2" in v.get("screen_name", "") for v in existing[tid].get("ui_verifications", [])):
                    needs_verify = True
                if tid == "TC-013" and "TC-014" not in existing and not any("Monthly budget" in " ".join(v.get("ui_texts", [])) or "Budget" in " ".join(v.get("ui_texts", [])) for v in existing[tid].get("ui_verifications", [])):
                    needs_verify = True
            else:
                needs_verify = False
            if needs_verify:
                print(f"[BACKFILL-VERIFY] Capturing real UI state for already-executed {tid}...", flush=True)
                if tid in {"TC-001", "TC-002", "TC-003", "TC-004"}:
                    if shared_recent_caps is None:
                        shared_recent_caps = self.verify_home_recent_activity("TC-001_to_004")
                    caps = shared_recent_caps
                else:
                    caps = self.verify_for_case(tid)
                existing[tid]["ui_verifications"] = caps
                ordered = [existing[x["tc_id"]] for x in cases if x["tc_id"] in existing]
                out_json.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")

        # Step B: Execute remaining cases with immediate UI verification after each actionable case
        for idx, case in enumerate(cases, 1):
            tc_id = case["tc_id"]
            if tc_id in existing and existing[tc_id].get("actual_response"):
                # Still verify if actionable and ui_verifications somehow missing
                if existing[tc_id].get("ui_verifications") is not None:
                    continue

            for nav_try in range(3):
                try:
                    self.go_to_kuboo_and_fresh()
                    break
                except Exception:
                    if nav_try == 2:
                        raise
                    time.sleep(0.8)
            if tc_id == "TC-065":
                setup_res = self._send_and_wait("Create a goal TripFund, target 20000 by Dec 2027", prev_regen_count=0)
                regen_now = len(self._find_xpath("//*[@content-desc='Regenerate']"))
                res = self._send_and_wait(case["prompt"], prev_regen_count=regen_now)
                res["context_setup_reply"] = setup_res["actual_response"]
            else:
                res = self._send_and_wait(case["prompt"], prev_regen_count=0)

            png_path = self.evidence_dir / "screenshots" / f"{tc_id}.png"
            xml_path = self.evidence_dir / "xml" / f"{tc_id}.xml"
            xml_path.write_text(res.pop("final_xml", ""), encoding="utf-8")
            try:
                self.driver.get_screenshot_as_file(str(png_path))
            except Exception:
                self.dev.capture_screenshot(png_path)

            ui_caps = self.verify_for_case(tc_id)

            row = {
                **case,
                **res,
                "screenshot_path": str(png_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "xml_path": str(xml_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "ui_verifications": ui_caps,
                "executed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            existing[tc_id] = row
            ordered = [existing[x["tc_id"]] for x in cases if x["tc_id"] in existing]
            out_json.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")

            ui_tag = f" | UI={[c['screen_name'] for c in ui_caps]}" if ui_caps else ""
            print(
                f"[{idx}/{total}] {tc_id} ({res['latency_sec']:.1f}s){ui_tag} | "
                f"{res['actual_response'].replace(chr(10), ' ')[:75]}",
                flush=True,
            )

        # Step C: Cleanup temporary test goal & restore user baseline budgets
        try:
            self.go_to_kuboo_and_fresh()
            self._send_and_wait("Delete my TripFund goal", prev_regen_count=0)
            self.go_to_kuboo_and_fresh()
            self._send_and_wait("Set monthly budget 50000", prev_regen_count=0)
            self.go_to_kuboo_and_fresh()
            self._send_and_wait("Set family budget 50000", prev_regen_count=0)
            print("[CLEANUP] Deleted TripFund and restored ₹50,000 monthly & family budgets.", flush=True)
        except Exception as exc:
            print(f"[CLEANUP WARN] {exc}", flush=True)

        return [existing[x["tc_id"]] for x in cases if x["tc_id"] in existing]


def main() -> None:
    cases = json.loads((PROJECT_ROOT / "test_data/ai_chat_func_65_cases.json").read_text(encoding="utf-8"))
    runner = Func65E2ERunner(serial="8e1c801", pin="123123")
    runner.run_all_e2e(cases, PROJECT_ROOT / "reports/execution/kubyn_ai_chat_func_65_raw.json")
    print("FUNC 65 E2E + UI VERIFICATION COMPLETE", flush=True)


if __name__ == "__main__":
    main()
