"""Read-only UI discovery of remaining Finance Engine screens on device 8e1c801."""
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.action_executor import ActionExecutor
from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.self_locator import SelfLocator

EV = Path("evidence/com.kubynapp/finance_155")


def cap(d, dev, name: str) -> str:
    xml = d.page_source
    (EV / "xml" / f"{name}.xml").write_text(xml, encoding="utf-8")
    dev.capture_screenshot(EV / "screenshots" / f"{name}.png")
    root = ET.fromstring(xml)
    items = []
    for e in root.iter():
        t = (e.attrib.get("text") or "").strip()
        cd = (e.attrib.get("content-desc") or "").strip()
        r = (e.attrib.get("resource-id") or "").split("/")[-1]
        cl = e.attrib.get("clickable") == "true"
        ed = "EditText" in (e.attrib.get("class") or "")
        if t or cd or ed:
            items.append((r, t[:55], cd[:45], "CL" if cl else "", "ED" if ed else ""))
    print(f"=== {name} ({len(items)} items) ===")
    for it in items[:45]:
        print(" ", it)
    return xml


def unlock_if_needed(d, ex):
    xml = d.page_source
    if "key-1" in xml or "Forgot PIN" in xml or "Welcome back" in xml:
        ex.tap_keypad_sequence("123123")
        time.sleep(2.5)


def go_back(d, ex):
    if "resource-id=\"com.kubynapp:id/back\"" in d.page_source or "content-desc=\"Back\"" in d.page_source:
        ex.tap("back")
    else:
        ex.press_back()
    time.sleep(1.2)


def go_finance_hub(d, ex):
    unlock_if_needed(d, ex)
    for _ in range(5):
        if "Finance hub" in d.page_source and "row-Finance hub" not in d.page_source:
            return
        if "row-Finance hub" in d.page_source:
            ex.tap("row-Finance hub")
            time.sleep(1.8)
            return
        if "tab-Account" in d.page_source:
            ex.tap("tab-Account")
            time.sleep(1.2)
            continue
        go_back(d, ex)


def main():
    dm = DriverManager.get_instance()
    dm.configure_target("com.kubynapp", serial="8e1c801")
    d = dm.get_driver()
    dev = DeviceManager("8e1c801")
    loc = SelfLocator(d, dev)
    ex = ActionExecutor(d, loc, dev)

    # Start from Account tab -> More features -> Calculators Currency
    unlock_if_needed(d, ex)
    for _ in range(4):
        if "tab-Account" in d.page_source or "calc-tab-currency" in d.page_source:
            break
        go_back(d, ex)

    if "calc-tab-currency" in d.page_source:
        ex.tap("calc-tab-sip")
        time.sleep(1.0)
        cap(d, dev, "27_calc_sip")
        ex.tap("calc-tab-emi")
        time.sleep(1.0)
        cap(d, dev, "28_calc_emi")
        ex.tap("calc-tab-currency")
        time.sleep(1.5)
        cap(d, dev, "29_calc_currency")
        go_back(d, ex)
        go_back(d, ex)

    # Go to Account -> inspect all rows for Security Alerts / Crypto / etc.
    go_finance_hub(d, ex)
    go_back(d, ex)  # back to Account
    cap(d, dev, "30_account_check_top")
    ex.scroll_down()
    time.sleep(0.7)
    cap(d, dev, "31_account_check_mid")
    ex.scroll_down()
    time.sleep(0.7)
    cap(d, dev, "32_account_check_bot")
    for name_cand in ["Security", "Alerts", "Security alerts"]:
        if name_cand in d.page_source:
            ex.tap(name_cand)
            time.sleep(1.5)
            cap(d, dev, "33_security_alerts")
            go_back(d, ex)
            break

    # Go to Finance Hub -> Forecast bottom, Income-drop simulator, Bills & reminders, Tax bottom
    for _ in range(3):
        ex.scroll_up()
        time.sleep(0.4)
    if "row-Finance hub" in d.page_source:
        ex.tap("row-Finance hub")
        time.sleep(1.5)

    # Forecast bottom
    if "Forecast" in d.page_source:
        ex.tap("Forecast")
        time.sleep(1.8)
        ex.scroll_down()
        time.sleep(0.6)
        ex.scroll_down()
        time.sleep(0.6)
        cap(d, dev, "34_forecast_bottom")
        go_back(d, ex)

    # Income-drop simulator
    if "Income-drop simulator" in d.page_source:
        ex.tap("Income-drop simulator")
        time.sleep(1.8)
        cap(d, dev, "35_income_drop_top")
        ex.scroll_down()
        time.sleep(0.6)
        cap(d, dev, "36_income_drop_scrolled")
        go_back(d, ex)

    # Tax planner bottom (4..8)
    for _ in range(3):
        if "Tax planner" in d.page_source:
            break
        ex.scroll_down()
        time.sleep(0.5)
    if "Tax planner" in d.page_source:
        ex.tap("Tax planner")
        time.sleep(1.5)
        for i in range(5):
            ex.scroll_down()
            time.sleep(0.5)
        for j in range(5, 9):
            cap(d, dev, f"37_tax_bottom_{j}")
            ex.scroll_down()
            time.sleep(0.5)
        go_back(d, ex)

    # Bills & reminders
    for _ in range(3):
        if "Bills & reminders" in d.page_source:
            break
        ex.scroll_down()
        time.sleep(0.5)
    if "Bills & reminders" in d.page_source:
        ex.tap("Bills & reminders")
        time.sleep(2.0)
        cap(d, dev, "38_bills_reminders_top")
        ex.scroll_down()
        time.sleep(0.6)
        cap(d, dev, "39_bills_reminders_scrolled")
        go_back(d, ex)

    # Markets search tests: RELIANCE, XYZ123, AAPL, BTC
    for _ in range(3):
        ex.scroll_up()
        time.sleep(0.4)
    if "Nifty 50" in d.page_source:
        ex.tap("Nifty 50")
        time.sleep(1.8)
        for label, sym in [("reliance", "RELIANCE"), ("xyz123", "XYZ123"), ("aapl", "AAPL"), ("btc", "BTC")]:
            ex.type_text("search", sym)
            time.sleep(1.8)
            cap(d, dev, f"40_market_search_{label}")
        go_back(d, ex)


if __name__ == "__main__":
    main()
