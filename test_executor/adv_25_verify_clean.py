"""Pull-to-refresh Home & inspect Today + Cash Wallet in History to verify exact cleanup."""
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
    if "key-1" in d.page_source or "Forgot PIN" in d.page_source:
        ex.tap_keypad_sequence("123123")
        time.sleep(2.5)

    # Check History -> Cash Wallet & Income tab & Today filter
    h = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='tab-History']")
    if h:
        h[0].click()
        time.sleep(2.0)
        # Scroll to very top of History
        d.swipe(360, 400, 360, 1250, 350)
        time.sleep(1.0)
        (EV / "xml/verify_hist_top.xml").write_text(d.page_source, encoding="utf-8")

        # Check Cash Wallet if visible
        cw = d.find_elements(AppiumBy.XPATH, "//*[contains(@text,'Cash Wallet') or contains(@content-desc,'Cash Wallet')]")
        if cw:
            cw[0].click()
            time.sleep(2.0)
            (EV / "xml/verify_cash_wallet.xml").write_text(d.page_source, encoding="utf-8")
            # Delete 1,000 yesterday cash entry if present
            txs = d.find_elements(AppiumBy.XPATH, "//*[contains(@content-desc,'1,000') or contains(@text,'1,000')]")
            if txs:
                txs[0].click()
                time.sleep(1.5)
                if tap_delete_on_detail(d):
                    print("[CLEANUP] Deleted 1,000 from Cash Wallet!", flush=True)
            back = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='back' or @content-desc='Back']")
            if back:
                back[0].click()
                time.sleep(1.2)

        # Check Income filter tab in History for 50,000
        inc_tab = d.find_elements(AppiumBy.XPATH, "//*[@text='Income' or @content-desc='Income']")
        if inc_tab:
            inc_tab[0].click()
            time.sleep(1.5)
            d.swipe(360, 1100, 360, 500, 350)
            time.sleep(0.8)
            tx50 = d.find_elements(AppiumBy.XPATH, "//*[contains(@content-desc,'50,000') or contains(@content-desc,'Added funds')]")
            if tx50:
                tx50[0].click()
                time.sleep(1.5)
                if tap_delete_on_detail(d):
                    print("[CLEANUP] Deleted 50,000 from Income History!", flush=True)

    # Return to Home & pull to refresh
    home = d.find_elements(AppiumBy.XPATH, "//*[@resource-id='tab-Home']")
    if home:
        home[0].click()
        time.sleep(2.0)
        d.swipe(360, 420, 360, 1250, 500)
        time.sleep(3.0)
        (EV / "xml/after_cleanup_home.xml").write_text(d.page_source, encoding="utf-8")
        d.get_screenshot_as_file(str(EV / "screenshots/after_cleanup_home.png"))
        print("[HOME CHECK SAVED]", flush=True)


if __name__ == "__main__":
    main()
