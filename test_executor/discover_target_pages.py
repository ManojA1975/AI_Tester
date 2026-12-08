"""Quick discovery of target verification screens + verify TC-001..TC-008 already persisted."""
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from appium.webdriver.common.appiumby import AppiumBy
from core.action_executor import ActionExecutor
from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.self_locator import SelfLocator

EV = PROJECT_ROOT / "evidence/com.kubynapp/ai_chat_func_65"
(EV / "verify_xml").mkdir(parents=True, exist_ok=True)
(EV / "verify_png").mkdir(parents=True, exist_ok=True)


def cap(d, name):
    xml = d.page_source
    (EV / "verify_xml" / f"{name}.xml").write_text(xml, encoding="utf-8")
    d.get_screenshot_as_file(str(EV / "verify_png" / f"{name}.png"))
    root = ET.fromstring(xml)
    items = []
    for e in root.iter():
        t = (e.attrib.get("text") or "").strip()
        cd = (e.attrib.get("content-desc") or "").strip()
        r = (e.attrib.get("resource-id") or "").split("/")[-1]
        if (t or r or cd) and (not t or ord(t[0]) < 0xF000):
            items.append((r, t[:55], cd[:55]))
    print(f"=== {name} ===", flush=True)
    for it in items[:35]:
        if it[0] or it[1] or it[2]:
            print(" ", it, flush=True)


def tap_xp(d, xp, wait=1.5):
    els = d.find_elements(AppiumBy.XPATH, xp)
    if els:
        els[0].click()
        time.sleep(wait)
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
        time.sleep(4.5)
    for _ in range(6):
        xml = d.page_source
        if "key-1" in xml or "Forgot PIN" in xml or "Welcome back" in xml:
            ex.tap_keypad_sequence("123123")
            time.sleep(3.0)
            continue
        if d.find_elements(AppiumBy.XPATH, "//*[@resource-id='tab-Home' or @resource-id='tab-History']"):
            break
        if tap_xp(d, "//*[@resource-id='back' or @content-desc='Back']", 1.2):
            continue
        time.sleep(1.5)
    cap(d, "disc_00_start_screen")

    # 1. History tab (verify TC-001..TC-007 live transactions!)
    if tap_xp(d, "//*[@resource-id='tab-History']", 2.2):
        cap(d, "disc_01_history_top")
        d.swipe(360, 1200, 360, 480, 380)
        time.sleep(0.8)
        cap(d, "disc_02_history_list")

    # 2. Home tab scroll to find Goals list
    if tap_xp(d, "//*[@resource-id='tab-Home']", 1.8):
        d.swipe(360, 450, 360, 1200, 300)
        time.sleep(1.0)
        cap(d, "disc_03_home_top")
        for i in range(1, 5):
            d.swipe(360, 1250, 360, 400, 380)
            time.sleep(0.6)
            cap(d, f"disc_04_home_scroll_{i}")

    # 3. Account -> More features -> Budget, Event budgets, Reminders, Family space (in Finance hub)
    if tap_xp(d, "//*[@resource-id='tab-Account']", 1.4):
        if tap_xp(d, "//*[@resource-id='row-More features']", 1.5):
            if tap_xp(d, "//*[@resource-id='feature-budget']", 1.8):
                cap(d, "disc_05_budget")
                tap_xp(d, "//*[@resource-id='back' or @content-desc='Back']", 1.0)
            if tap_xp(d, "//*[@resource-id='feature-festival']", 1.8):
                cap(d, "disc_06_event_budgets")
                tap_xp(d, "//*[@resource-id='back' or @content-desc='Back']", 1.0)
            if tap_xp(d, "//*[@resource-id='feature-reminders']", 1.8):
                cap(d, "disc_07_reminders")
                tap_xp(d, "//*[@resource-id='back' or @content-desc='Back']", 1.0)
            tap_xp(d, "//*[@resource-id='back' or @content-desc='Back']", 1.0)
        if tap_xp(d, "//*[@resource-id='row-Finance hub']", 1.6):
            d.swipe(360, 1200, 360, 450, 380)
            time.sleep(0.6)
            if tap_xp(d, "//*[contains(@content-desc,'Family space') or @text='Family space']", 1.8):
                cap(d, "disc_08_family_space")
                tap_xp(d, "//*[@resource-id='back' or @content-desc='Back']", 1.0)
            tap_xp(d, "//*[@resource-id='back' or @content-desc='Back']", 1.0)


if __name__ == "__main__":
    main()
