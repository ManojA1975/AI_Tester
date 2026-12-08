"""Focused live runner for Home alerts/profiles/gold/goal-form + full TAX-001..TAX-022 on 8e1c801."""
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
RESULTS = {}


def parse_xy_rows(xml: str):
    root = ET.fromstring(xml)
    items = []
    for e in root.iter():
        t = (e.attrib.get("text") or "").strip()
        if t and ord(t[0]) < 0xF000:
            b = e.attrib.get("bounds", "[0,0][0,0]")
            pts = b.replace("][", ",").strip("[]").split(",")
            x1, y1, x2, y2 = map(int, pts)
            items.append((y1, x1, t))
    items.sort()
    return [{"y": y, "x": x, "text": t} for y, x, t in items]


def cap(d, dev, name: str):
    xml = d.page_source
    (EV / "xml" / f"{name}.xml").write_text(xml, encoding="utf-8")
    dev.capture_screenshot(EV / "screenshots" / f"{name}.png")
    rows = parse_xy_rows(xml)
    RESULTS[name] = rows
    print(f"[CAP] {name}: {len(rows)} nodes", flush=True)
    return xml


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


def tap_text(d, sub: str, wait: float = 1.4) -> bool:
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


def hide_kb(d):
    try:
        if d.is_keyboard_shown():
            d.hide_keyboard()
            time.sleep(0.3)
    except Exception:
        pass


def swipe_up(d, dist: int = 900):
    hide_kb(d)
    d.swipe(360, 1280, 360, max(220, 1280 - dist), 380)
    time.sleep(0.55)


def swipe_down(d, dist: int = 950):
    hide_kb(d)
    d.swipe(360, 320, 360, min(1420, 320 + dist), 380)
    time.sleep(0.5)


def scroll_to_top_tax(d):
    for _ in range(10):
        els = find_id(d, "chip-2025-26")
        if els and els[0].rect["y"] >= 150:
            return
        swipe_down(d, 1000)


def scroll_find_id(d, rid: str, max_swipes: int = 18, step: int = 850):
    max_cy = 1495 if rid == "tax-save" else 1340
    for _ in range(max_swipes):
        els = find_id(d, rid)
        if els:
            rect = els[0].rect
            cy = rect["y"] + rect["height"] / 2
            if 180 <= cy <= max_cy:
                return els[0]
            if cy > max_cy:
                swipe_up(d, 500)
                continue
            if cy < 180:
                swipe_down(d, 500)
                continue
        swipe_up(d, step)
    return None


def set_field(d, rid: str, val: str):
    el = scroll_find_id(d, rid, max_swipes=14, step=700)
    if el is None:
        scroll_to_top_tax(d)
        el = scroll_find_id(d, rid, max_swipes=14, step=700)
    if el is None:
        print(f"[WARN] missing {rid}", flush=True)
        return None
    el.click()
    time.sleep(0.25)
    el.clear()
    el.send_keys(val)
    time.sleep(0.25)
    actual = el.text
    hide_kb(d)
    print(f"[FIELD] {rid} <- {val!r} | got={actual!r}", flush=True)
    return actual


FIELD_ORDER = [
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


def go_tax_planner(d, ex):
    ensure_app(d, ex)
    for _ in range(7):
        if find_id(d, "chip-2025-26") or find_id(d, "tax-save"):
            scroll_to_top_tax(d)
            return True
        if tap_text(d, "Tax planner", 2.0):
            scroll_to_top_tax(d)
            return True
        if find_id(d, "tab-Account"):
            tap_id(d, "tab-Account", 1.2)
            tap_id(d, "row-Finance hub", 1.8)
            swipe_up(d, 550)
            continue
        if not tap_id(d, "back", 1.0):
            if d.current_package == "com.kubynapp":
                ex.press_back()
                time.sleep(1.0)
            ensure_app(d, ex)
    return False


def capture_tax_result(d, dev, prefix: str):
    time.sleep(1.4)
    cap(d, dev, f"{prefix}_r1")
    swipe_up(d, 850)
    cap(d, dev, f"{prefix}_r2")
    swipe_up(d, 850)
    cap(d, dev, f"{prefix}_r3")
    swipe_up(d, 850)
    cap(d, dev, f"{prefix}_r4")


def run_tax_case(d, dev, tag: str, year_chip: str, fields: dict, modified: set):
    scroll_to_top_tax(d)
    tap_id(d, year_chip, 0.7)
    to_reset = [r for r in FIELD_ORDER if r in (modified - set(fields.keys()))]
    for rid in to_reset:
        set_field(d, rid, "25" if rid == "tax-age" else "0")
        modified.discard(rid)
    if to_reset and any(FIELD_ORDER.index(r) < FIELD_ORDER.index(k) for r in to_reset for k in fields if k in FIELD_ORDER):
        pass
    scroll_to_top_tax(d)
    for rid in FIELD_ORDER:
        if rid in fields:
            set_field(d, rid, str(fields[rid]))
            if rid != "tax-age":
                modified.add(rid)
    btn = scroll_find_id(d, "tax-save", max_swipes=18, step=900)
    if not btn:
        print(f"[ERR] tax-save not found for {tag}", flush=True)
        cap(d, dev, f"{tag}_nosave")
        return
    btn.click()
    time.sleep(2.2)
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

    # First capture Notifications/Alerts, Gold, Profiles, Create Goal screen
    ensure_app(d, ex)
    for _ in range(6):
        if find_id(d, "tab-Home"):
            tap_id(d, "tab-Home", 1.5)
            swipe_down(d, 900)
            swipe_down(d, 900)
            break
        if not tap_id(d, "back", 1.0):
            ex.press_back()
            time.sleep(1.0)
    if tap_id(d, "home-bell", 1.8):
        cap(d, dev, "p2_notif_top")
        tap_text(d, "Alerts", 1.2)
        cap(d, dev, "p2_notif_alerts")
        tap_id(d, "back", 1.0)
    if tap_id(d, "home-quick-goal", 1.6):
        cap(d, dev, "p2_create_goal_form")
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

    # Go to Tax Planner and reset anything leftover from prior aborted run
    go_tax_planner(d, ex)
    modified = {"tax-other_income.other"}  # left over from task-12929

    run_tax_case(d, dev, "tax_01_15L_other", "chip-2025-26", {"tax-age": "25", "tax-other_income.other": "1500000"}, modified)
    run_tax_case(d, dev, "tax_02_16L_other", "chip-2025-26", {"tax-other_income.other": "1600000"}, modified)
    run_tax_case(d, dev, "tax_03_3L_other", "chip-2025-26", {"tax-other_income.other": "300000"}, modified)
    run_tax_case(d, dev, "tax_04_7L_other", "chip-2025-26", {"tax-other_income.other": "700000"}, modified)
    run_tax_case(d, dev, "tax_13_710k_marginal", "chip-2025-26", {"tax-other_income.other": "710000"}, modified)
    run_tax_case(d, dev, "tax_05_10L_other", "chip-2025-26", {"tax-other_income.other": "1000000"}, modified)
    run_tax_case(d, dev, "tax_06_17L_sal_2526", "chip-2025-26", {"tax-gross_salary": "1700000"}, modified)
    run_tax_case(d, dev, "tax_06b_17L_sal_2627", "chip-2026-27", {"tax-gross_salary": "1700000"}, modified)
    run_tax_case(d, dev, "tax_08_80c_1L", "chip-2025-26", {"tax-gross_salary": "1200000", "tax-deductions.sec80c": "100000"}, modified)
    run_tax_case(d, dev, "tax_09_80c_2L", "chip-2025-26", {"tax-gross_salary": "1200000", "tax-deductions.sec80c": "200000"}, modified)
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
    run_tax_case(d, dev, "tax_14_80c_50k", "chip-2025-26", {"tax-gross_salary": "1200000", "tax-deductions.sec80c": "50000"}, modified)
    run_tax_case(d, dev, "tax_19_80c_5L", "chip-2025-26", {"tax-gross_salary": "1200000", "tax-deductions.sec80c": "500000"}, modified)
    run_tax_case(d, dev, "tax_16_zero_inc", "chip-2025-26", {"tax-gross_salary": "0"}, modified)

    # Negative validation tests
    scroll_to_top_tax(d)
    neg_results = {
        "neg_income": set_field(d, "tax-gross_salary", "-100000"),
        "alpha_income": set_field(d, "tax-gross_salary", "abc"),
        "neg_80c": set_field(d, "tax-deductions.sec80c", "-10000"),
    }
    cap(d, dev, "tax_neg_inputs_check")
    # Clean restore zeroed form back to saved 0 baseline
    set_field(d, "tax-gross_salary", "0")
    set_field(d, "tax-deductions.sec80c", "0")
    btn = scroll_find_id(d, "tax-save", max_swipes=18, step=900)
    if btn:
        btn.click()
        time.sleep(1.5)
        tap_id(d, "back", 1.0)

    Path("evidence/com.kubynapp/finance_155/part2_tax_rows.json").write_text(
        json.dumps({"screens": RESULTS, "neg_inputs": neg_results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("PART 2 TAX COMPLETE:", len(RESULTS), "captures | neg=", neg_results, flush=True)


if __name__ == "__main__":
    main()
