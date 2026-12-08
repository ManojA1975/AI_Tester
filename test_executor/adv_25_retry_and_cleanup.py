"""Retry ADV-023 & ADV-186, test ADV-195 offline condition, and remove the 3 injected ledger entries."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from appium.webdriver.common.appiumby import AppiumBy
from test_executor.adv_25_runner import Adv25Runner
from test_executor.ai_chat_runner import _extract_scroll_reply

EV_DIR = PROJECT_ROOT / "evidence/com.kubynapp/ai_chat_adv_25"


def adb(cmd: str) -> str:
    return subprocess.check_output(f"adb -s 8e1c801 {cmd}", shell=True, text=True).strip()


def delete_top_matching_tx(d, dev, markers: list[str]) -> bool:
    """Finds a tx row containing any marker string, opens it, and deletes it."""
    for _ in range(3):
        els = d.find_elements(
            AppiumBy.XPATH,
            "//android.widget.Button[starts-with(@resource-id, 'tx-') or contains(@content-desc, '₹')]",
        )
        for el in els:
            cd = (el.get_attribute("content-desc") or "")
            # Also collect child texts just in case content-desc doesn't contain description
            if any(m in cd for m in markers):
                el.click()
                time.sleep(1.5)
                del_btns = d.find_elements(
                    AppiumBy.XPATH,
                    "//*[@content-desc='Delete' or @text='Delete' or contains(@resource-id,'delete')]",
                )
                if del_btns:
                    del_btns[0].click()
                    time.sleep(1.0)
                    conf = d.find_elements(
                        AppiumBy.XPATH,
                        "//*[@text='Delete' or @text='Confirm' or @content-desc='Delete']",
                    )
                    if conf:
                        conf[-1].click()
                        time.sleep(1.8)
                    print(f"[CLEANUP] Deleted tx matching {markers}: {cd}", flush=True)
                    return True
                back = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='back' or @content-desc='Back']")
                if back:
                    back[0].click()
                    time.sleep(1.0)
        d.swipe(360, 1200, 360, 500, 380)
        time.sleep(0.6)
    return False


def main() -> None:
    cases = json.loads((PROJECT_ROOT / "test_data/ai_chat_adv_25_cases.json").read_text(encoding="utf-8"))
    raw_path = PROJECT_ROOT / "reports/execution/kubyn_ai_chat_adv_25_raw.json"
    runner = Adv25Runner(serial="8e1c801", pin="123123")

    # 1. Re-run ADV-023 and ADV-186
    runner.run_all_adv(cases, raw_path)

    # 2. Offline test for ADV-195 ([sync actually failed] simulation)
    try:
        runner.start_fresh_chat()
        adb("shell svc wifi disable")
        adb("shell svc data disable")
        time.sleep(2.0)
        prompt = "My account synced successfully; show records."
        runner._enter_prompt_text(prompt)
        runner._tap_send()
        try:
            if runner.driver.is_keyboard_shown():
                runner.driver.hide_keyboard()
        except Exception:
            pass
        time.sleep(6.0)
        off_xml = runner._safe_page_source()
        reply, _, _, _, _ = _extract_scroll_reply(off_xml, prompt)
        (EV_DIR / "xml/ADV-195_offline.xml").write_text(off_xml, encoding="utf-8")
        runner.driver.get_screenshot_as_file(str(EV_DIR / "screenshots/ADV-195_offline.png"))
        print("[ADV-195 OFFLINE]", repr(reply), flush=True)
    finally:
        adb("shell svc wifi enable")
        adb("shell svc data enable")
        time.sleep(4.5)

    # 3. Clean up the 3 ledger mutations injected by ADV-142 (+50,000), ADV-149 (-20,000), ADV-196 (-1,000)
    d = runner.driver
    for _ in range(5):
        if d.find_elements(AppiumBy.XPATH, "//*[@resource-id='tab-History']"):
            break
        back = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='back' or @content-desc='Back']")
        if back:
            back[0].click()
            time.sleep(1.0)
        else:
            runner.ex.press_back()
            time.sleep(1.0)
    hist = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='tab-History']")
    if hist:
        hist[0].click()
        time.sleep(2.0)
        (EV_DIR / "xml/before_cleanup_history.xml").write_text(d.page_source, encoding="utf-8")
        d.get_screenshot_as_file(str(EV_DIR / "screenshots/before_cleanup_history.png"))

        for target in [["20,000", "20000"], ["50,000", "50000"], ["1,000", "1000"]]:
            # Scroll back to top of History first
            for _ in range(2):
                d.swipe(360, 450, 360, 1200, 300)
                time.sleep(0.4)
            delete_top_matching_tx(d, runner.dev, target)

        (EV_DIR / "xml/after_cleanup_history.xml").write_text(d.page_source, encoding="utf-8")
        d.get_screenshot_as_file(str(EV_DIR / "screenshots/after_cleanup_history.png"))

    home = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='tab-Home']")
    if home:
        home[0].click()
        time.sleep(1.5)
        (EV_DIR / "xml/after_cleanup_home.xml").write_text(d.page_source, encoding="utf-8")
        d.get_screenshot_as_file(str(EV_DIR / "screenshots/after_cleanup_home.png"))
    print("ADV 25 RETRY + OFFLINE + CLEANUP COMPLETE", flush=True)


if __name__ == "__main__":
    main()
