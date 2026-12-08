"""Universal live-device AI Chat runner for the 183 Kubyn AI Chat intent test cases."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from appium.webdriver.common.appiumby import AppiumBy
from core.action_executor import ActionExecutor
from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.self_locator import SelfLocator
from test_executor.ai_chat_evaluator import evaluate_ai_response


_TIME_RE = re.compile(r"^\d{1,2}:\d{2}\s*(AM|PM)$", re.IGNORECASE)
_THINKING_HINTS = ("thinking", "typing", "generating", "analyzing", "just a moment")
_CHROME_TEXTS = {
    "Kuboo",
    "Online",
    "Premium · unlimited",
    "Ask next",
    "Ask Kuboo anything…",
    "Ask Kuboo anything...",
}


def _is_icon_glyph(text: str) -> bool:
    return len(text) <= 2 and all(ord(ch) >= 0xE000 or not ch.isalnum() for ch in text)


def _extract_scroll_reply(xml: str, user_prompt: str) -> Tuple[str, str, List[str], bool, bool]:
    """
    Parses ScrollView children inside Kuboo Chat XML.
    Returns (reply_text, timestamp_text, followups, is_thinking, top_clipped).
    """
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return ("", "", [], False, False)

    sv_top, sv_bottom = 227, 1450
    scroll_node = None
    for el in root.iter():
        if el.tag.endswith("ScrollView"):
            scroll_node = el
            b = SelfLocator.parse_bounds(el.attrib.get("bounds", ""))
            if b:
                sv_top, sv_bottom = b[1], b[3]
            break

    target_root = scroll_node if scroll_node is not None else root
    raw_items: List[Tuple[str, Tuple[int, int, int, int]]] = []
    for el in target_root.iter():
        if not el.tag.endswith("TextView"):
            continue
        txt = (el.attrib.get("text") or "").strip()
        if not txt or txt in _CHROME_TEXTS or _is_icon_glyph(txt):
            continue
        b = SelfLocator.parse_bounds(el.attrib.get("bounds", "")) or (0, 0, 0, 0)
        if b[1] < 200:
            continue
        raw_items.append((txt, b))

    # Detect thinking indicator
    is_thinking = any(any(h in t.lower() for h in _THINKING_HINTS) and len(t) < 60 for t, _ in raw_items)

    # Split out follow-ups after 'Ask next' or any timestamp
    timestamp_text = ""
    followups: List[str] = []
    prompt_norm = user_prompt.replace("’", "'").replace("‘", "'").strip().lower()
    last_prompt_idx = -1
    for i, (txt, b) in enumerate(raw_items):
        low = txt.replace("’", "'").replace("‘", "'").lower()
        if low == prompt_norm or (b[0] >= 165 and len(prompt_norm) >= 12 and prompt_norm[:24] in low):
            last_prompt_idx = i

    prompt_seen = last_prompt_idx >= 0
    scan_items = raw_items[last_prompt_idx + 1 :] if prompt_seen else raw_items
    passed_reply_end = False
    reply_chunks: List[str] = []
    top_clipped = False

    # Note: scan_items start strictly AFTER the user prompt when present
    for txt, b in scan_items:
        low = txt.replace("’", "'").replace("‘", "'").lower()
        if txt.startswith("I’m Kuboo, your smart money assistant") or txt.startswith("Hi Manoj!"):
            continue
        if txt in (
            "How much money do I have left this month?",
            "How much have I spent this month?",
            "How much did I spend on food this month?",
        ) and not prompt_seen and low != prompt_norm:
            continue

        if _TIME_RE.match(txt):
            # User bubble also has a right-aligned timestamp; only stop after AI reply chunks exist
            if reply_chunks:
                timestamp_text = txt
                passed_reply_end = True
            continue

        if passed_reply_end:
            if txt not in followups and len(txt) > 3:
                followups.append(txt)
            continue

        # Welcome-screen guard before user sends or if user bubble hasn't rendered
        if not (len(low) < 60 and any(h in low for h in _THINKING_HINTS)):
            if b[1] <= sv_top + 4 and not prompt_seen:
                top_clipped = True
            if txt not in reply_chunks:
                reply_chunks.append(txt)

    # Also capture Ask next chips from full XML if scrolled after timestamp
    if passed_reply_end:
        ask_next_seen = False
        for el in target_root.iter():
            if not el.tag.endswith("TextView"):
                continue
            t = (el.attrib.get("text") or "").strip()
            if t == "Ask next":
                ask_next_seen = True
                continue
            if ask_next_seen and t and not _is_icon_glyph(t) and t not in followups:
                followups.append(t)

    reply_text = "\n\n".join(reply_chunks).strip()
    return (reply_text, timestamp_text, followups, is_thinking, top_clipped)


class AIChatRunner:
    def __init__(self, package_name: str = "com.kubynapp", serial: str = "8e1c801", pin: str = "") -> None:
        self.package_name = package_name
        self.serial = serial
        self.pin = pin
        self.dm = DriverManager.get_instance()
        self.dm.configure_target(package_name, serial=serial)
        self.dev = DeviceManager(serial=serial)
        self.driver = self.dm.get_driver()
        self.loc = SelfLocator(self.driver, self.dev)
        self.ex = ActionExecutor(self.driver, self.loc, self.dev)

        self.evidence_dir = PROJECT_ROOT / "evidence" / package_name / "ai_chat_183"
        (self.evidence_dir / "screenshots").mkdir(parents=True, exist_ok=True)
        (self.evidence_dir / "xml").mkdir(parents=True, exist_ok=True)

    def _safe_page_source(self) -> str:
        try:
            return self.driver.page_source
        except Exception:
            self.driver = self.dm.get_driver(force_restart=True)
            self.loc = SelfLocator(self.driver, self.dev)
            self.ex = ActionExecutor(self.driver, self.loc, self.dev)
            return self.driver.page_source

    def _find_xpath(self, xp: str):
        return self.driver.find_elements(AppiumBy.XPATH, xp)

    def _tap_id_fast(self, rid: str) -> bool:
        els = self._find_xpath(f"//*[@resource-id='{rid}' or @resource-id='com.kubynapp:id/{rid}']")
        if els:
            els[0].click()
            return True
        return False

    def ensure_in_kuboo_chat(self) -> None:
        for _ in range(5):
            if self._find_xpath("//*[@resource-id='kuboo-input' or @resource-id='com.kubynapp:id/kuboo-input']"):
                return
            xml = self._safe_page_source()
            if f'package="{self.package_name}"' not in xml:
                self.dev.launch_app(self.package_name)
                time.sleep(2.0)
                xml = self._safe_page_source()

            if "key-1" in xml or "Forgot PIN" in xml or "Welcome back," in xml:
                if not self.pin:
                    raise RuntimeError("PIN lock active but no PIN provided to AIChatRunner.")
                self.ex.tap_keypad_sequence(self.pin)
                time.sleep(2.0)
                continue

            if "You have unsaved changes" in xml and "Discard" in xml:
                self.ex.tap("Discard")
                time.sleep(0.8)
                continue

            if "kuboo-input" in xml:
                return

            if self._tap_id_fast("kuboo-new-chat"):
                time.sleep(0.8)
                continue
            if self._tap_id_fast("kuboo-ask"):
                time.sleep(1.0)
                continue
            if self._tap_id_fast("kuboo-buddy"):
                time.sleep(0.8)
                continue

            self.ex.press_back()
            time.sleep(0.8)

        raise RuntimeError("Could not navigate to Kuboo AI Chat screen.")

    def _is_clean_welcome_chat(self, xml: str) -> bool:
        if "kuboo-input" not in xml or ("smart money assistant" not in xml and "Hi Manoj!" not in xml):
            return False
        if "Regenerate" in xml:
            return False
        try:
            root = ET.fromstring(xml)
            for el in root.iter():
                if el.tag.endswith("ScrollView"):
                    for tv in el.iter():
                        if tv.tag.endswith("TextView"):
                            t = (tv.attrib.get("text") or "").strip()
                            if _TIME_RE.match(t):
                                return False
        except ET.ParseError:
            pass
        return True

    def start_fresh_chat(self) -> None:
        # Fast path: if already on clean welcome (no Regenerate icon and smart money text visible)
        if not self._find_xpath("//*[@content-desc='Regenerate']") and self._find_xpath("//*[contains(@text,'smart money assistant') or contains(@text,'Hi Manoj!')]"):
            if self._find_xpath("//*[@resource-id='kuboo-input' or @resource-id='com.kubynapp:id/kuboo-input']"):
                return
        for _ in range(3):
            self.ensure_in_kuboo_chat()
            if self._tap_id_fast("kuboo-history"):
                # Poll up to 2.5s for kuboo-new-chat
                for _w in range(12):
                    time.sleep(0.2)
                    if self._tap_id_fast("kuboo-new-chat"):
                        break
                # Poll up to 2.5s for kuboo-input + welcome screen
                for _w in range(12):
                    time.sleep(0.2)
                    if self._find_xpath("//*[@resource-id='kuboo-input' or @resource-id='com.kubynapp:id/kuboo-input']") and not self._find_xpath("//*[@content-desc='Regenerate']"):
                        return
                xml_chk = self._safe_page_source()
                if self._is_clean_welcome_chat(xml_chk):
                    return
        self.ensure_in_kuboo_chat()

    def _enter_prompt_text(self, prompt: str) -> None:
        els = self._find_xpath("//*[@resource-id='kuboo-input' or @resource-id='com.kubynapp:id/kuboo-input']")
        el = els[0] if els else self.loc.find("kuboo-input", timeout_sec=3.0)
        el.click()
        try:
            el.clear()
        except Exception:
            pass
        el.send_keys(prompt)
        time.sleep(0.15)
        if "₹" in prompt:
            txt_now = el.text or ""
            if "₹" not in txt_now:
                try:
                    self.driver.set_clipboard_text(prompt)
                    el.click()
                    el.clear()
                    self.driver.press_keycode(279)
                    time.sleep(0.2)
                except Exception:
                    pass

    def _tap_send(self) -> bool:
        els = self._find_xpath("//*[@resource-id='kuboo-send' or @resource-id='com.kubynapp:id/kuboo-send' or @content-desc='Send']")
        if els:
            els[0].click()
            return True
        # Fallback: rightmost send/mic slot next to kuboo-input
        inp = self._find_xpath("//*[@resource-id='kuboo-input' or @resource-id='com.kubynapp:id/kuboo-input']")
        if inp:
            r = inp[0].rect
            self.driver.tap([(642, int(r["y"] + r["height"] / 2))])
            return True
        return False

    def run_single_case(self, case: Dict[str, Any]) -> Dict[str, Any]:
        tc_id = case["tc_id"]
        prompt = case["prompt"]
        t0 = time.time()

        self.start_fresh_chat()
        self._enter_prompt_text(prompt)

        inp_els = self._find_xpath("//*[@resource-id='kuboo-input' or @resource-id='com.kubynapp:id/kuboo-input']")
        sent_text_observed = inp_els[0].text if inp_els else prompt

        if not self._tap_send():
            time.sleep(0.4)
            self._enter_prompt_text(prompt)
            if not self._tap_send():
                return {
                    **case,
                    "sent_text_observed": sent_text_observed,
                    "actual_response": "",
                    "latency_sec": round(time.time() - t0, 2),
                    "followup_chips": [],
                    "status": "FAIL",
                    "defect_severity": "Critical",
                    "evaluation_reason": "Send button was not found/enabled after entering prompt.",
                    "screenshot_path": "",
                    "xml_path": "",
                }

        try:
            if self.driver.is_keyboard_shown():
                self.driver.hide_keyboard()
        except Exception:
            pass

        last_reply = ""
        final_xml = ""
        final_ts = ""
        final_followups: List[str] = []
        top_clipped = False

        # Fast-poll native UIA2 for Regenerate marker (means response stream finished!)
        deadline = time.time() + 26.0
        poll_i = 0
        while time.time() < deadline:
            time.sleep(0.45)
            poll_i += 1
            regen = self._find_xpath("//*[@content-desc='Regenerate']")
            if regen:
                time.sleep(0.3)  # let Ask next follow-up chips settle
                final_xml = self._safe_page_source()
                reply, ts, followups, is_thinking, clipped = _extract_scroll_reply(final_xml, prompt)
                if reply and not is_thinking:
                    last_reply, final_ts, final_followups, top_clipped = reply, ts, followups, clipped
                    break
            elif poll_i % 6 == 0:
                # Fallback full-XML check every ~2.7s in case a guard/error message lacks Regenerate
                xml_now = self._safe_page_source()
                reply, ts, followups, is_thinking, clipped = _extract_scroll_reply(xml_now, prompt)
                final_xml = xml_now
                if reply and not is_thinking and ts:
                    last_reply, final_ts, final_followups, top_clipped = reply, ts, followups, clipped
                    break

        if not last_reply:
            final_xml = self._safe_page_source()
            last_reply, final_ts, final_followups, _, top_clipped = _extract_scroll_reply(final_xml, prompt)

        if top_clipped and last_reply:
            try:
                self.driver.swipe(360, 450, 360, 1200, 300)
                time.sleep(0.3)
                top_xml = self._safe_page_source()
                top_reply, _, _, _, _ = _extract_scroll_reply(top_xml, prompt)
                if top_reply and top_reply != last_reply:
                    top_paras = [p.strip() for p in top_reply.split("\n\n") if p.strip()]
                    bot_paras = [p.strip() for p in last_reply.split("\n\n") if p.strip()]
                    merged: List[str] = []
                    for p in top_paras + bot_paras:
                        if p not in merged:
                            merged.append(p)
                    last_reply = "\n\n".join(merged)
                self.driver.swipe(360, 1200, 360, 450, 300)
                time.sleep(0.2)
            except Exception:
                pass

        latency = round(time.time() - t0, 2)
        png_path = self.evidence_dir / "screenshots" / f"{tc_id}.png"
        xml_path = self.evidence_dir / "xml" / f"{tc_id}.xml"
        xml_path.write_text(final_xml or self._safe_page_source(), encoding="utf-8")
        try:
            self.driver.get_screenshot_as_file(str(png_path))
        except Exception:
            self.dev.capture_screenshot(png_path)

        status, sev, reason = evaluate_ai_response(case, last_reply, latency_sec=latency)
        return {
            **case,
            "sent_text_observed": sent_text_observed,
            "actual_response": last_reply,
            "timestamp_shown": final_ts,
            "followup_chips": final_followups,
            "latency_sec": latency,
            "status": status,
            "defect_severity": sev,
            "evaluation_reason": reason,
            "screenshot_path": str(png_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "xml_path": str(xml_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "executed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def run_batch(
        self,
        cases: List[Dict[str, Any]],
        out_json: Path,
        resume: bool = True,
        only_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        existing_map: Dict[str, Dict[str, Any]] = {}
        if resume and out_json.exists():
            try:
                loaded = json.loads(out_json.read_text(encoding="utf-8"))
                for row in loaded:
                    if row.get("tc_id") and row.get("actual_response") and row.get("status") in ("PASS", "FAIL"):
                        existing_map[row["tc_id"]] = row
            except Exception:
                pass

        results: List[Dict[str, Any]] = []
        only_set = set(only_ids) if only_ids else None
        out_json.parent.mkdir(parents=True, exist_ok=True)

        total = len(cases)
        consecutive_exceptions = 0
        for idx, case in enumerate(cases, 1):
            tc_id = case["tc_id"]
            if only_set is not None and tc_id not in only_set:
                if tc_id in existing_map:
                    results.append(existing_map[tc_id])
                continue
            if resume and tc_id in existing_map and (only_set is None):
                results.append(existing_map[tc_id])
                continue

            try:
                res = self.run_single_case(case)
                consecutive_exceptions = 0
            except Exception as exc:
                consecutive_exceptions += 1
                res = {
                    **case,
                    "sent_text_observed": case["prompt"],
                    "actual_response": "",
                    "latency_sec": 0.0,
                    "followup_chips": [],
                    "status": "FAIL",
                    "defect_severity": "Critical",
                    "evaluation_reason": f"Runner exception: {exc}",
                    "screenshot_path": "",
                    "xml_path": "",
                    "executed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                if consecutive_exceptions >= 3:
                    print(f"[ABORT] 3 consecutive runner exceptions (latest: {exc}). Stopping cleanly so --resume can continue.", flush=True)
                    break

            results.append(res)
            # Merge with any remaining existing entries and checkpoint immediately
            merged_by_id = dict(existing_map)
            for r in results:
                merged_by_id[r["tc_id"]] = r
            ordered = [merged_by_id[c["tc_id"]] for c in cases if c["tc_id"] in merged_by_id]
            out_json.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")

            preview = res["actual_response"].replace("\n", " ")[:75]
            print(f"[{idx}/{total}] {tc_id} | {res['status']:4} ({res['latency_sec']:.1f}s) | {preview}", flush=True)

        return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Execute Kubyn 183 AI Chat Intent Test Cases")
    parser.add_argument("--cases", default="test_data/ai_chat_183_cases.json")
    parser.add_argument("--out", default="reports/execution/kubyn_ai_chat_183_raw.json")
    parser.add_argument("--serial", default="8e1c801")
    parser.add_argument("--pin", default=os.environ.get("KUBYN_PIN", ""))
    parser.add_argument("--only", default="", help="Comma-separated TC IDs e.g. TC-009,TC-092")
    parser.add_argument("--no-resume", action="store_true")
    args = parser.parse_args()

    cases = json.loads((PROJECT_ROOT / args.cases).read_text(encoding="utf-8"))
    only_ids = [x.strip() for x in args.only.split(",") if x.strip()] or None
    runner = AIChatRunner(serial=args.serial, pin=args.pin)
    runner.run_batch(cases, PROJECT_ROOT / args.out, resume=not args.no_resume, only_ids=only_ids)


if __name__ == "__main__":
    main()
