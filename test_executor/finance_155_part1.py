"""Live Part 1 Finance Engine UI execution on device 8e1c801 (non-Tax modules)."""
import json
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
(EV / "xml").mkdir(parents=True, exist_ok=True)
(EV / "screenshots").mkdir(parents=True, exist_ok=True)
OBS = {}


def extract_texts(xml: str):
    root = ET.fromstring(xml)
    out = []
    seen = set()
    for e in root.iter():
        t = (e.attrib.get("text") or "").strip()
        cd = (e.attrib.get("content-desc") or "").strip()
        r = (e.attrib.get("resource-id") or "").split("/")[-1]
        for s in (t, cd):
            if s and s not in seen and s != "Kuboo" and ord(s[0]) < 0xF000:
                seen.add(s)
                out.append(f"[{r}] {s}" if r else s)
    return out


def cap(d, dev, name: str):
    xml = d.page_source
    (EV / "xml" / f"{name}.xml").write_text(xml, encoding="utf-8")
    dev.capture_screenshot(EV / "screenshots" / f"{name}.png")
    texts = extract_texts(xml)
    OBS[name] = texts
    print(f"[CAP] {name}: {len(texts)} texts", flush=True)
    return texts


def ensure_app(d, ex):
    if d.current_package != "com.kubynapp":
        d.activate_app("com.kubynapp")
        time.sleep(3.5)
    xml = d.page_source
    if "key-1" in xml or "Forgot PIN" in xml or "Welcome back" in xml:
        ex.tap_keypad_sequence("123123")
        time.sleep(2.5)


def find_id(d, rid: str):
    return d.find_elements(AppiumBy.XPATH, f"//*[@resource-id='{rid}' or @resource-id='com.kubynapp:id/{rid}']")


def tap_id(d, rid: str, wait: float = 1.4) -> bool:
    els = find_id(d, rid)
    if els:
        els[0].click()
        time.sleep(wait)
        return True
    return False


def tap_text(d, sub: str, wait: float = 1.6) -> bool:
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


def swipe_up(d, dist: int = 900):
    d.swipe(360, 1250, 360, max(200, 1250 - dist), 450)
    time.sleep(0.7)


def swipe_down(d, dist: int = 900):
    d.swipe(360, 350, 360, min(1400, 350 + dist), 450)
    time.sleep(0.7)


def go_home(d, ex):
    ensure_app(d, ex)
    for _ in range(6):
        if tap_id(d, "tab-Home", 1.2):
            return
        if not tap_id(d, "back", 1.0):
            if d.current_package == "com.kubynapp":
                ex.press_back()
                time.sleep(1.0)
            ensure_app(d, ex)


def open_finance_hub(d, ex):
    go_home(d, ex)
    tap_id(d, "tab-Account", 1.2)
    for _ in range(3):
        if tap_id(d, "row-Finance hub", 1.8):
            return True
        swipe_down(d)
    return False


def main():
    dm = DriverManager.get_instance()
    dm.configure_target("com.kubynapp", serial="8e1c801")
    d = dm.get_driver()
    dev = DeviceManager("8e1c801")
    loc = SelfLocator(d, dev)
    ex = ActionExecutor(d, loc, dev)

    # 1. Notifications / Alerts (FRD-*) & Home -> Gold, Profiles
    go_home(d, ex)
    if tap_id(d, "home-bell", 2.0):
        cap(d, dev, "p1_notifications_1")
        if tap_text(d, "Alerts", 1.2):
            cap(d, dev, "p1_notifications_alerts")
        swipe_up(d)
        cap(d, dev, "p1_notifications_alerts_2")
        tap_id(d, "back", 1.0)

    # Gold price & Money profiles on Home
    swipe_up(d, 700)
    if tap_id(d, "home-gold-price-card", 2.0):
        cap(d, dev, "p1_gold_price")
        tap_id(d, "back", 1.0)
    if tap_id(d, "home-profiles-details", 2.0):
        cap(d, dev, "p1_profiles_top")
        swipe_up(d)
        cap(d, dev, "p1_profiles_bot")
        tap_id(d, "back", 1.0)

    # 2. Analytics tab (Goals / Cashflow / Allocation checks for FAS-*)
    if tap_id(d, "tab-Analytics", 2.0):
        cap(d, dev, "p1_analytics_top")
        swipe_up(d)
        cap(d, dev, "p1_analytics_mid")
        swipe_up(d)
        cap(d, dev, "p1_analytics_bot")

    # 3. Finance hub checks
    if open_finance_hub(d, ex):
        # 3a. Spending insights RUN 1 & RUN 2 (SPD-001..SPD-005)
        if tap_text(d, "Spending insights", 2.8):
            cap(d, dev, "p1_spd_run1_top")
            swipe_up(d)
            cap(d, dev, "p1_spd_run1_mid")
            swipe_up(d)
            cap(d, dev, "p1_spd_run1_bot")
            tap_id(d, "back", 1.0)
        if tap_text(d, "Spending insights", 2.8):
            cap(d, dev, "p1_spd_run2_top")
            tap_id(d, "back", 1.0)

        # 3b. Forecast full scroll (FCS-001..FCS-015)
        if tap_text(d, "Forecast", 3.0):
            cap(d, dev, "p1_fcs_top")
            swipe_up(d, 800)
            cap(d, dev, "p1_fcs_mid")
            swipe_up(d, 900)
            cap(d, dev, "p1_fcs_bot")
            swipe_up(d, 900)
            cap(d, dev, "p1_fcs_end")
            tap_id(d, "back", 1.0)

        # 3c. Health score top & bot (FIN-001..FIN-014)
        if tap_text(d, "Financial health", 2.5):
            cap(d, dev, "p1_fin_top")
            swipe_up(d, 900)
            cap(d, dev, "p1_fin_bot")
            tap_id(d, "back", 1.0)

        # 3d. Bills & reminders (BSP-001..BSP-019)
        swipe_up(d, 900)
        if tap_text(d, "Bills & reminders", 2.2):
            cap(d, dev, "p1_bsp_upcoming")
            if tap_id(d, "seg-paid", 1.5):
                cap(d, dev, "p1_bsp_paid")
            if tap_id(d, "seg-skipped", 1.5):
                cap(d, dev, "p1_bsp_skipped")
            tap_id(d, "back", 1.0)

    # 4. More features -> Calculators (Currency USD->INR, EMI) + Markets (Stocks & Crypto checks)
    go_home(d, ex)
    tap_id(d, "tab-Account", 1.2)
    if tap_id(d, "row-More features", 1.5):
        # Reminders check
        if tap_id(d, "feature-reminders", 2.0):
            cap(d, dev, "p1_more_reminders")
            tap_id(d, "back", 1.0)

        # Calculators -> Currency interactive USD->INR + EMI interactive
        if tap_id(d, "feature-calculators", 1.5):
            if tap_id(d, "calc-tab-emi", 1.2):
                tap_id(d, "calculate-emi", 1.2)
                cap(d, dev, "p1_calc_emi_res")
            if tap_id(d, "calc-tab-currency", 1.8):
                amt = find_id(d, "fx-amount")
                if amt:
                    amt[0].click()
                    amt[0].clear()
                    amt[0].send_keys("100")
                    time.sleep(0.5)
                tap_id(d, "fx-convert", 1.5)
                cap(d, dev, "p1_calc_fx_100usd")
            tap_id(d, "back", 1.0)

        # Markets -> Stock Advisor & Crypto search verification
        if tap_id(d, "feature-stocks", 2.0):
            for label, sym in [
                ("reliance", "RELIANCE"),
                ("xyz123", "XYZ123"),
                ("aapl", "AAPL"),
                ("btc", "BTC"),
                ("eth", "ETH"),
                ("sol", "SOL"),
                ("doge", "DOGE"),
                ("xrp", "XRP"),
                ("123", "123"),
            ]:
                el = find_id(d, "search")[0]
                el.clear()
                el.send_keys(sym)
                time.sleep(1.6)
                cap(d, dev, f"p1_mkt_{label}")
                if label == "reliance":
                    rel = d.find_elements(AppiumBy.XPATH, "//*[contains(@resource-id, 'asset-stock-RELIANCE')]")
                    if rel:
                        rel[0].click()
                        time.sleep(2.5)
                        cap(d, dev, "p1_stk_rel_top")
                        # Test 1M/3M/6M/1Y timeframe buttons too
                        for tf in ["1M", "3M", "6M", "1Y"]:
                            tap_text(d, tf, 0.8)
                        cap(d, dev, "p1_stk_rel_1y")
                        swipe_up(d, 1000)
                        cap(d, dev, "p1_stk_rel_bot")
                        tap_id(d, "back", 1.0)
            tap_id(d, "clear-search", 1.0)
            cap(d, dev, "p1_mkt_cleared")
            tap_id(d, "back", 1.0)
        tap_id(d, "back", 1.0)

    Path("evidence/com.kubynapp/finance_155/part1_obs.json").write_text(
        json.dumps(OBS, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("PART 1 COMPLETE:", len(OBS), "screens captured.", flush=True)


if __name__ == "__main__":
    main()
