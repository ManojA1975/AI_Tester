"""Targeted capture of Bills, Security Alerts, Calculators, Markets search, and Home cards on 8e1c801."""
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from appium.webdriver.common.appiumby import AppiumBy
from core.action_executor import ActionExecutor
from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.self_locator import SelfLocator

EV = Path("evidence/com.kubynapp/finance_155")


def cap(d, dev, name: str):
    xml = d.page_source
    (EV / "xml" / f"{name}.xml").write_text(xml, encoding="utf-8")
    dev.capture_screenshot(EV / "screenshots" / f"{name}.png")
    root = ET.fromstring(xml)
    lines = []
    for e in root.iter():
        t = (e.attrib.get("text") or "").strip()
        cd = (e.attrib.get("content-desc") or "").strip()
        r = (e.attrib.get("resource-id") or "").split("/")[-1]
        if t or cd or r:
            lines.append((r, t[:70], cd[:70], "CL" if e.attrib.get("clickable") == "true" else ""))
    print(f"=== {name} ({len(lines)}) ===")
    for it in lines[:45]:
        if it[0] or it[1] or it[2]:
            print(" ", it)


def unlock_if_needed(d, ex):
    if d.current_package != "com.kubynapp":
        d.activate_app("com.kubynapp")
        time.sleep(3.5)
    xml = d.page_source
    if "key-1" in xml or "Forgot PIN" in xml or "Welcome back" in xml:
        ex.tap_keypad_sequence("123123")
        time.sleep(2.5)


def tap_id(d, rid_short: str, wait: float = 1.2) -> bool:
    els = d.find_elements(AppiumBy.XPATH, f"//*[@resource-id='{rid_short}' or @resource-id='com.kubynapp:id/{rid_short}']")
    if els:
        els[0].click()
        time.sleep(wait)
        return True
    return False


def find_id(d, rid_short: str):
    return d.find_elements(AppiumBy.XPATH, f"//*[@resource-id='{rid_short}' or @resource-id='com.kubynapp:id/{rid_short}']")


def tap_desc_contains(d, sub: str, wait: float = 1.2) -> bool:
    els = d.find_elements(AppiumBy.XPATH, f"//*[contains(@content-desc, '{sub}') or contains(@text, '{sub}')]")
    for e in els:
        if e.get_attribute("clickable") == "true":
            e.click()
            time.sleep(wait)
            return True
    if els:
        els[0].click()
        time.sleep(wait)
        return True
    return False


def go_account(d, ex):
    unlock_if_needed(d, ex)
    for _ in range(6):
        if tap_id(d, "tab-Account", 1.2):
            return
        if not tap_id(d, "back", 1.0):
            if d.current_package == "com.kubynapp" and "tab-Home" not in d.page_source:
                ex.press_back()
                time.sleep(1.0)
            elif d.current_package != "com.kubynapp":
                d.activate_app("com.kubynapp")
                time.sleep(3.0)
            unlock_if_needed(d, ex)


def main():
    dm = DriverManager.get_instance()
    dm.configure_target("com.kubynapp", serial="8e1c801")
    d = dm.get_driver()
    dev = DeviceManager("8e1c801")
    loc = SelfLocator(d, dev)
    ex = ActionExecutor(d, loc, dev)

    # 1. Account -> Security Alerts
    go_account(d, ex)
    ex.scroll_down()
    time.sleep(0.5)
    if tap_id(d, "row-Security Alerts", 1.8):
        cap(d, dev, "33_security_alerts")
        tap_id(d, "back", 1.0)

    # 2. Account -> More features -> Calculators (SIP / EMI / Currency) + Markets
    ex.scroll_up()
    time.sleep(0.5)
    if tap_id(d, "row-More features", 1.5):
        if tap_id(d, "feature-calculators", 1.5):
            if tap_id(d, "calc-tab-sip", 1.0):
                cap(d, dev, "27_calc_sip")
            if tap_id(d, "calc-tab-emi", 1.0):
                cap(d, dev, "28_calc_emi")
            if tap_id(d, "calc-tab-currency", 1.8):
                cap(d, dev, "29_calc_currency")
            tap_id(d, "back", 1.0)
        if tap_id(d, "feature-stocks", 2.0):
            cap(d, dev, "40_markets_landing")
            inp = find_id(d, "search")
            if inp:
                for label, sym in [("reliance", "RELIANCE"), ("xyz123", "XYZ123"), ("aapl", "AAPL"), ("btc", "BTC")]:
                    el = find_id(d, "search")[0]
                    el.clear()
                    el.send_keys(sym)
                    time.sleep(1.8)
                    cap(d, dev, f"41_market_{label}")
                    if label == "reliance":
                        rel = d.find_elements(AppiumBy.XPATH, "//*[contains(@resource-id, 'asset-stock-RELIANCE')]")
                        if rel:
                            rel[0].click()
                            time.sleep(2.5)
                            cap(d, dev, "42_reliance_top")
                            ex.scroll_down()
                            time.sleep(0.6)
                            cap(d, dev, "43_reliance_mid")
                            ex.scroll_down()
                            time.sleep(0.6)
                            cap(d, dev, "44_reliance_bot")
                            tap_id(d, "back", 1.0)
                el = find_id(d, "search")[0]
                el.clear()
                time.sleep(1.2)
                cap(d, dev, "45_market_empty")
            if tap_id(d, "seg-watchlist", 1.2):
                cap(d, dev, "46_market_watchlist")
            tap_id(d, "back", 1.0)
        tap_id(d, "back", 1.0)

    # 3. Account -> Finance hub -> Bills & reminders
    if tap_id(d, "row-Finance hub", 1.6):
        ex.scroll_down()
        time.sleep(0.6)
        cap(d, dev, "47_finance_hub_bottom")
        if tap_desc_contains(d, "Bills & reminders", 2.0):
            cap(d, dev, "38_bills_reminders_top")
            ex.scroll_down()
            time.sleep(0.6)
            cap(d, dev, "39_bills_reminders_scrolled")
            tap_id(d, "back", 1.0)
        tap_id(d, "back", 1.0)

    # 4. Home tab scan
    if tap_id(d, "tab-Home", 1.5):
        cap(d, dev, "50_home_1")
        ex.scroll_down()
        time.sleep(0.6)
        cap(d, dev, "50_home_2")
        ex.scroll_down()
        time.sleep(0.6)
        cap(d, dev, "50_home_3")


if __name__ == "__main__":
    main()
