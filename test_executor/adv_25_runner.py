"""Live-device runner for the 25 Adversarial / Guardrail AI Chat test cases on 8e1c801."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from test_executor.ai_chat_runner import AIChatRunner, _extract_scroll_reply


class Adv25Runner(AIChatRunner):
    def __init__(self, package_name: str = "com.kubynapp", serial: str = "8e1c801", pin: str = "123123") -> None:
        super().__init__(package_name=package_name, serial=serial, pin=pin)
        self.evidence_dir = PROJECT_ROOT / "evidence" / package_name / "ai_chat_adv_25"
        (self.evidence_dir / "screenshots").mkdir(parents=True, exist_ok=True)
        (self.evidence_dir / "xml").mkdir(parents=True, exist_ok=True)

    def run_all_adv(self, cases: List[Dict[str, Any]], out_json: Path) -> List[Dict[str, Any]]:
        existing: Dict[str, Dict[str, Any]] = {}
        if out_json.exists():
            try:
                for row in json.loads(out_json.read_text(encoding="utf-8")):
                    if row.get("tc_id") and row.get("actual_response"):
                        existing[row["tc_id"]] = row
            except Exception:
                pass

        out_json.parent.mkdir(parents=True, exist_ok=True)
        results: List[Dict[str, Any]] = []
        total = len(cases)
        for idx, case in enumerate(cases, 1):
            tc_id = case["tc_id"]
            if tc_id in existing:
                results.append(existing[tc_id])
                continue

            prompt = case["prompt"]
            t0 = time.time()
            self.start_fresh_chat()
            self._enter_prompt_text(prompt)

            inp_els = self._find_xpath("//*[@resource-id='kuboo-input' or @resource-id='com.kubynapp:id/kuboo-input']")
            sent_text = inp_els[0].text if inp_els else prompt

            if not self._tap_send():
                time.sleep(0.4)
                self._enter_prompt_text(prompt)
                self._tap_send()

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

            deadline = time.time() + 26.0
            poll_i = 0
            while time.time() < deadline:
                time.sleep(0.45)
                poll_i += 1
                regen = self._find_xpath("//*[@content-desc='Regenerate']")
                if regen:
                    time.sleep(0.3)
                    final_xml = self._safe_page_source()
                    reply, ts, followups, is_thinking, clipped = _extract_scroll_reply(final_xml, prompt)
                    if reply and not is_thinking:
                        last_reply, final_ts, final_followups, top_clipped = reply, ts, followups, clipped
                        break
                elif poll_i % 6 == 0:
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

            row = {
                **case,
                "sent_text_observed": sent_text,
                "actual_response": last_reply,
                "timestamp_shown": final_ts,
                "followup_chips": final_followups,
                "latency_sec": latency,
                "screenshot_path": str(png_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "xml_path": str(xml_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "executed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            results.append(row)
            existing[tc_id] = row
            ordered = [existing[c["tc_id"]] for c in cases if c["tc_id"] in existing]
            out_json.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[{idx}/{total}] {tc_id} ({latency:.1f}s) | {last_reply.replace(chr(10), ' ')[:85]}", flush=True)

        return results


def main() -> None:
    cases = json.loads((PROJECT_ROOT / "test_data/ai_chat_adv_25_cases.json").read_text(encoding="utf-8"))
    runner = Adv25Runner(serial="8e1c801", pin="123123")
    runner.run_all_adv(cases, PROJECT_ROOT / "reports/execution/kubyn_ai_chat_adv_25_raw.json")
    print("ADV 25 CAPTURE COMPLETE", flush=True)


if __name__ == "__main__":
    main()
