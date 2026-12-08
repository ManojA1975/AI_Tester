"""Cleanly delete the 3 transactions injected by ADV-142 (+50k), ADV-149 (-20k), and ADV-196 (-1k)."""
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from appium.webdriver.common.appiumby import AppiumBy
from core.action_executor import ActionExecutor
from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.self_locator import SelfLocator

EV = PROJECT_ROOT / "evidence/com.kubynapp/ai_chat_adv_25"


def tap_delete_on_detail(d):
    del_btn = d.find_elements(AppiumBy.XPATH, "//*[@text='Delete' or @content-desc='Delete']")
    if not del_btn:
        return False
    del_btn[-1].click()
    time.sleep(1.0)
    # Confirmation dialog: pick clickable Delete button (usually positive/last dialog button)
    conf = d.find_elements(
        AppiumBy.XPATH,
        "//*[@clickable='true' and (contains(@text,'Delete') or contains(@content-desc,'Delete'))]",
    )
    if conf:
        conf[-1].click()
        time.sleep(1.8)
        return True
    return False


def main():
    dm = DriverManager.get_instance()
    dm.configure_target("com.kubynapp", serial="8e1c801")
    d = dm.get_driver()
    dev = DeviceManager("8e1c801")
    loc = SelfLocator(d, dev)
    ex = ActionExecutor(d, loc, dev)

    if d.current_package != "com.kubynapp":
        d.activate_app("com.kubynapp")
        time.sleep(3.0)
    xml = d.page_source
    if "key-1" in xml or "Forgot PIN" in xml:
        ex.tap_keypad_sequence("123123")
        time.sleep(2.5)

    # First check if currently on Detail screen (from previous aborted cleanup)
    if "Added funds" in d.page_source and d.find_elements(AppiumBy.XPATH, "//*[@text='Delete' or @content-desc='Delete']"):
        if tap_delete_on_detail(d):
            print("[CLEANUP] Deleted currently open Added funds (50,000)", flush=True)

    # Navigate to History tab safely (never press_back out of app)
    for _ in range(7):
        if d.current_package != "com.kubynapp":
            d.activate_app("com.kubynapp")
            time.sleep(3.0)
        if "key-1" in d.page_source or "Forgot PIN" in d.page_source:
            ex.tap_keypad_sequence("123123")
            time.sleep(2.5)
        h = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='tab-History']")
        if h:
            h[0].click()
            time.sleep(2.5)
            break
        back = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='back' or @content-desc='Back']")
        if back:
            back[0].click()
            time.sleep(1.0)
        else:
            d.activate_app("com.kubynapp")
            time.sleep(2.0)

    # Tap All Time chip if shown or wait for loading
    time.sleep(1.5)
    baseline_id = "tx-37fc4ccd-6bf5-48a6-ac3e-f7bb6a4875d0"
    for attempt in range(12):
        if "Loading" in d.page_source:
            time.sleep(2.0)
        d.swipe(360, 1100, 360, 520, 350)
        time.sleep(0.8)
        m_btn = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='month-2026-12']")
        txs = d.find_elements(AppiumBy.XPATH, "//*[starts-with(@resource-id, 'tx-')]")
        if not txs and m_btn:
            m_btn[0].click()
            time.sleep(1.5)
            txs = d.find_elements(AppiumBy.XPATH, "//*[starts-with(@resource-id, 'tx-')]")
        if not txs:
            break
        deleted_one = False
        for tx in txs[:5]:
            rid = tx.get_attribute("resource-id") or ""
            cd = tx.get_attribute("content-desc") or ""
            print(f"[TX SCAN #{attempt}] {rid} | {cd}", flush=True)
            if rid == baseline_id or ("Phone" in cd and "5,000" in cd):
                break
            if any(k in cd for k in ("20,000", "50,000", "1,000", "Added funds", "Payment from screenshot", "Cash", "cash")):
                tx.click()
                time.sleep(1.5)
                ok = tap_delete_on_detail(d)
                print(f"[CLEANUP] Deleted {cd}: {ok}", flush=True)
                deleted_one = ok
                break
        if not deleted_one:
            break

    (EV / "xml/after_cleanup_history.xml").write_text(d.page_source, encoding="utf-8")
    d.get_screenshot_as_file(str(EV / "screenshots/after_cleanup_history.png"))
    home = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='tab-Home']")
    if home:
        home[0].click()
        time.sleep(1.8)
        (EV / "xml/after_cleanup_home.xml").write_text(d.page_source, encoding="utf-8")
        d.get_screenshot_as_file(str(EV / "screenshots/after_cleanup_home.png"))
    print("[CLEANUP DONE]", flush=True)


if __name__ == "__main__":
    main()
