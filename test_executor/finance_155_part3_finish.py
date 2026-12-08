"""Fast 30s final UI verification: 12.1L marginal relief, TAX-017/018/020 negative checks, Alerts, and Goal form."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.action_executor import ActionExecutor
from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.self_locator import SelfLocator
from test_executor.finance_155_tax_run import (
    cap,
    ensure_app,
    find_id,
    go_tax_planner,
    run_tax_case,
    scroll_find_id,
    scroll_to_top_tax,
    set_field,
    swipe_down,
    swipe_up,
    tap_id,
    tap_text,
)

EV = Path("evidence/com.kubynapp/finance_155")


def main():
    dm = DriverManager.get_instance()
    try:
        dm.quit_driver()
    except Exception:
        pass
    dm.configure_target("com.kubynapp", serial="8e1c801")
    d = dm.get_driver()
    dev = DeviceManager("8e1c801")
    loc = SelfLocator(d, dev)
    ex = ActionExecutor(d, loc, dev)

    # 1. Home -> Notifications -> Alerts + Create Goal form
    ensure_app(d, ex)
    for _ in range(5):
        if find_id(d, "tab-Home"):
            tap_id(d, "tab-Home", 1.5)
            swipe_down(d, 900)
            swipe_down(d, 900)
            break
        if not tap_id(d, "back", 1.0):
            ex.press_back()
            time.sleep(1.0)
    if tap_id(d, "home-bell", 2.0):
        cap(d, dev, "p3_notif_top")
        tap_text(d, "Alerts", 1.2)
        cap(d, dev, "p3_notif_alerts")
        tap_id(d, "back", 1.0)
    swipe_up(d, 450)
    if tap_id(d, "home-quick-goal", 1.6):
        cap(d, dev, "p3_create_goal_form")
        tap_id(d, "back", 1.0)

    # 2. Tax Planner: 12.1L marginal relief + negative input validation + baseline restore
    go_tax_planner(d, ex)
    mod = set()
    run_tax_case(
        d, dev, "tax_13b_1210k_marginal", "chip-2025-26",
        {"tax-other_income.other": "1210000"}, mod,
    )
    scroll_to_top_tax(d)
    set_field(d, "tax-other_income.other", "0")
    neg_results = {
        "neg_income": set_field(d, "tax-gross_salary", "-100000"),
        "alpha_income": set_field(d, "tax-gross_salary", "abc"),
        "neg_80c": set_field(d, "tax-deductions.sec80c", "-10000"),
    }
    cap(d, dev, "tax_neg_inputs_check")

    # Restore clean 0 baseline
    scroll_to_top_tax(d)
    set_field(d, "tax-gross_salary", "0")
    set_field(d, "tax-deductions.sec80c", "0")
    btn = scroll_find_id(d, "tax-save", max_swipes=18, step=900)
    if btn:
        btn.click()
        time.sleep(1.5)
        tap_id(d, "back", 1.0)

    (EV / "part2_tax_rows.json").write_text(
        json.dumps({"neg_inputs": neg_results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("PART 3 COMPLETE | neg=", neg_results, flush=True)


if __name__ == "__main__":
    main()
