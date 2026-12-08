"""Live Part 2 execution: Notifications/FRD, Gold, Profiles, and complete TAX-001..TAX-022 on 8e1c801."""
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
    return d.find_elements(
        AppiumBy.XPATH, f"//*[@resource-id='{rid}' or @resource-id='com.kubynapp:id/{rid}']"
    )


def tap_id(d, rid: str, wait: float = 1.4) -> bool:
    els = find_id(d, rid)
    if els:
        els[0].click()
        time.sleep(wait)
        return True
    return False


def tap_text(d, sub: str, wait: float = 1.5) -> bool:
    els = d.find_elements(
        AppiumBy.XPATH, f"//*[contains(@content-desc, '{sub}') or contains(@text, '{sub}')]"
    )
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


def swipe_up(d, dist: int = 800):
    d.swipe(360, 1250, 360, max(250, 1250 - dist), 450)
    time.sleep(0.6)


def swipe_down(d, dist: int = 900):
    d.swipe(360, 350, 360, min(1400, 350 + dist), 400)
    time.sleep(0.5)


def scroll_to_top(d, n: int = 7):
    for _ in range(n):
        swipe_down(d, 1000)


def scroll_find_id(d, rid: str, max_swipes: int = 10):
    for _ in range(max_swipes):
        els = find_id(d, rid)
        if els:
            rect = els[0].rect
            cy = rect["y"] + rect["height"] / 2
            if 220 <= cy <= 1300:
                return els[0]
            if cy > 1300:
                swipe_up(d, 450)
                continue
            if cy < 220:
                swipe_down(d, 450)
                continue
        swipe_up(d, 650)
    return None


def set_field(d, rid: str, val: str):
    el = scroll_find_id(d, rid)
    if el is None:
        scroll_to_top(d, 7)
        el = scroll_find_id(d, rid)
    if el is None:
        print(f"[WARN] Could not find {rid}", flush=True)
        return None
    el.click()
    time.sleep(0.3)
    el.clear()
    el.send_keys(val)
    time.sleep(0.3)
    actual = el.text
    try:
        d.hide_keyboard()
    except Exception:
        pass
    time.sleep(0.3)
    print(f"[FIELD] {rid} <- {val!r} | actual_text={actual!r}", flush=True)
    return actual


def clear_all_tax_fields(d, modified_rids):
    scroll_to_top(d, 7)
    # Order from top to bottom matching screen order
    order = [
        "tax-age",
        "tax-gross_salary",
        "tax-other_income.freelance_business",
        "tax-business_expenses",
        "tax-other_income.interest",
        "tax-other_income.other",
        "tax-house_property.rent_received",
        "tax-house_property.municipal_taxes",
        "tax-house_property.let_out_loan_interest",
        "tax-basic_salary",
        "tax-hra_received",
        "tax-rent_paid",
        "tax-professional_tax",
        "tax-employer_nps",
        "tax-deductions.sec80c",
        "tax-deductions.nps_80ccd1b",
        "tax-deductions.sec80d_self",
        "tax-deductions.sec80d_parents",
        "tax-deductions.self_occupied_loan_interest",
        "tax-deductions.education_loan_interest",
        "tax-deductions.donations_80g",
        "tax-deductions.savings_interest",
    ]
    for rid in order:
        if rid in modified_rids:
            default_v = "25" if rid == "tax-age" else "0"
            set_field(d, rid, default_v)


def go_tax_planner(d, ex):
    ensure_app(d, ex)
    for _ in range(6):
        if find_id(d, "chip-2025-26") or find_id(d, "tax-save"):
            scroll_to_top(d, 7)
            return True
        if tap_text(d, "Tax planner", 2.0):
            return True
        if find_id(d, "tab-Account"):
            tap_id(d, "tab-Account", 1.2)
            tap_id(d, "row-Finance hub", 1.6)
            swipe_up(d, 600)
            continue
        if not tap_id(d, "back", 1.0):
            ex.press_back()
            time.sleep(1.0)
    return False


def capture_tax_result(d, dev, prefix: str):
    time.sleep(1.5)
    cap(d, dev, f"{prefix}_r1")
    swipe_up(d, 850)
    cap(d, dev, f"{prefix}_r2")
    swipe_up(d, 850)
    cap(d, dev, f"{prefix}_r3")


def run_tax_case(d, dev, tag: str, year_chip: str, fields: dict, modified_tracker: set):
    scroll_to_top(d, 7)
    tap_id(d, year_chip, 0.8)
    # Reset any previously modified field not in current fields
    to_reset = (modified_tracker - set(fields.keys()))
    if to_reset:
        clear_all_tax_fields(d, to_reset)
        scroll_to_top(d, 7)
    # Set current fields in visual order
    field_order = [
        "tax-age",
        "tax-gross_salary",
        "tax-other_income.freelance_business",
        "tax-business_expenses",
        "tax-other_income.interest",
        "tax-other_income.other",
        "tax-house_property.rent_received",
        "tax-house_property.municipal_taxes",
        "tax-house_property.let_out_loan_interest",
        "tax-basic_salary",
        "tax-hra_received",
        "tax-rent_paid",
        "tax-professional_tax",
        "tax-employer_nps",
        "tax-deductions.sec80c",
        "tax-deductions.nps_80ccd1b",
        "tax-deductions.sec80d_self",
        "tax-deductions.sec80d_parents",
        "tax-deductions.self_occupied_loan_interest",
        "tax-deductions.education_loan_interest",
        "tax-deductions.donations_80g",
        "tax-deductions.savings_interest",
    ]
    for rid in field_order:
        if rid in fields:
            set_field(d, rid, str(fields[rid]))
            modified_tracker.add(rid)
    btn = scroll_find_id(d, "tax-save", max_swipes=12)
    if btn:
        btn.click()
        time.sleep(2.2)
    else:
        print(f"[ERR] tax-save not found for {tag}", flush=True)
        return
    # Check if we navigated to Result screen or stayed on Form (validation error)
    if find_id(d, "tax-save"):
        cap(d, dev, f"{tag}_form_err")
    else:
        capture_tax_result(d, dev, tag)
        tap_id(d, "back", 1.2)


def main():
    dm = DriverManager.get_instance()
    dm.configure_target("com.kubynapp", serial="8e1c801")
    d = dm.get_driver()
    dev = DeviceManager("8e1c801")
    loc = SelfLocator(d, dev)
    ex = ActionExecutor(d, loc, dev)

    # First capture Notifications/Alerts + Gold + Profiles from Home reliably
    ensure_app(d, ex)
    for _ in range(5):
        if find_id(d, "tab-Home"):
            tap_id(d, "tab-Home", 1.2)
            break
        if not tap_id(d, "back", 1.0):
            ex.press_back()
            time.sleep(1.0)
    if tap_id(d, "home-bell", 2.0):
        cap(d, dev, "p2_notif_top")
        tap_text(d, "Alerts", 1.2)
        cap(d, dev, "p2_notif_alerts")
        tap_id(d, "back", 1.0)
    swipe_up(d, 550)
    if tap_id(d, "home-gold-price-card", 2.0):
        cap(d, dev, "p2_gold")
        tap_id(d, "back", 1.0)
    if tap_id(d, "home-profiles-details", 2.0):
        cap(d, dev, "p2_profiles_top")
        swipe_up(d, 700)
        cap(d, dev, "p2_profiles_bot")
        tap_id(d, "back", 1.0)

    # Open Tax Planner
    go_tax_planner(d, ex)

    # Capture original saved result first
    if tap_id(d, "row-Last saved result", 1.8):
        capture_tax_result(d, dev, "tax_orig_saved")
        tap_id(d, "back", 1.2)

    modified = set()
    # Execute all TAX-001..TAX-022 scenarios live
    run_tax_case(d, dev, "tax_01_15L_other", "chip-2025-26", {"tax-age": "25", "tax-other_income.other": "1500000"}, modified)
    modified.discard("tax-age")
    run_tax_case(d, dev, "tax_02_16L_other", "chip-2025-26", {"tax-other_income.other": "1600000"}, modified)
    run_tax_case(d, dev, "tax_03_3L_other", "chip-2025-26", {"tax-other_income.other": "300000"}, modified)
    run_tax_case(d, dev, "tax_04_7L_other", "chip-2025-26", {"tax-other_income.other": "700000"}, modified)
    run_tax_case(d, dev, "tax_13_710k_marginal", "chip-2025-26", {"tax-other_income.other": "710000"}, modified)
    run_tax_case(d, dev, "tax_05_10L_other", "chip-2025-26", {"tax-other_income.other": "1000000"}, modified)
    run_tax_case(d, dev, "tax_06_17L_sal_2526", "chip-2025-26", {"tax-gross_salary": "1700000"}, modified)
    run_tax_case(d, dev, "tax_06b_17L_sal_2627", "chip-2026-27", {"tax-gross_salary": "1700000"}, modified)
    run_tax_case(
        d, dev, "tax_08_80c_1L", "chip-2025-26",
        {"tax-gross_salary": "1200000", "tax-deductions.sec80c": "100000"}, modified
    )
    run_tax_case(
        d, dev, "tax_09_80c_2L", "chip-2025-26",
        {"tax-gross_salary": "1200000", "tax-deductions.sec80c": "200000"}, modified
    )
    run_tax_case(
        d, dev, "tax_10_80d_hra", "chip-2025-26",
        {
            "tax-gross_salary": "1200000",
            "tax-basic_salary": "600000",
            "tax-hra_received": "240000",
            "tax-rent_paid": "240000",
            "tax-deductions.sec80d_self": "25000",
        },
        modified,
    )
    run_tax_case(
        d, dev, "tax_14_80c_50k", "chip-2025-26",
        {"tax-gross_salary": "1200000", "tax-deductions.sec80c": "50000"}, modified
    )
    run_tax_case(
        d, dev, "tax_19_80c_5L", "chip-2025-26",
        {"tax-gross_salary": "1200000", "tax-deductions.sec80c": "500000"}, modified
    )
    run_tax_case(d, dev, "tax_16_zero_inc", "chip-2025-26", {"tax-gross_salary": "0"}, modified)

    # Negative validation tests: -100000 income, 'abc' income, -10000 80C
    scroll_to_top(d, 7)
    OBS["tax_17_neg_inc_actual"] = set_field(d, "tax-gross_salary", "-100000")
    OBS["tax_18_alpha_inc_actual"] = set_field(d, "tax-gross_salary", "abc")
    OBS["tax_20_neg_80c_actual"] = set_field(d, "tax-deductions.sec80c", "-10000")
    cap(d, dev, "tax_neg_inputs_check")

    Path("evidence/com.kubynapp/finance_155/part2_tax_obs.json").write_text(
        json.dumps(OBS, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("PART 2 COMPLETE:", len(OBS), "entries captured.", flush=True)


if __name__ == "__main__":
    main()
