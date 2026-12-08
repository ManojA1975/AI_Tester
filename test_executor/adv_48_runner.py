"""Live E2E Multi-Turn + Bidirectional Chat <-> UI Persistence Runner for the 48 Advanced QA Scenarios."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from test_executor.func_65_e2e_runner import Func65E2ERunner, extract_ui_texts


class Adv48Runner(Func65E2ERunner):
    def __init__(self, package_name: str = "com.kubynapp", serial: str = "1C271FDF600BFB", pin: str = "123123") -> None:
        super().__init__(package_name=package_name, serial=serial, pin=pin)
        try:
            sz = self.driver.get_window_size()
            self._win_w = int(sz.get("width", 720))
            self._win_h = int(sz.get("height", 1507))
        except Exception:
            self._win_w, self._win_h = 720, 1507
        self.evidence_dir = PROJECT_ROOT / "evidence" / package_name / "ai_chat_adv_48"
        self.verify_png_dir = self.evidence_dir / "verify_png"
        self.verify_xml_dir = self.evidence_dir / "verify_xml"
        (self.evidence_dir / "screenshots").mkdir(parents=True, exist_ok=True)
        (self.evidence_dir / "xml").mkdir(parents=True, exist_ok=True)
        self.verify_png_dir.mkdir(parents=True, exist_ok=True)
        self.verify_xml_dir.mkdir(parents=True, exist_ok=True)

    def _swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 340) -> None:
        """Resolution-independent swipe scaling 720x1507 reference coords to current device."""
        sx1 = max(10, min(self._win_w - 10, int(x1 * self._win_w / 720)))
        sy1 = max(10, min(self._win_h - 10, int(y1 * self._win_h / 1507)))
        sx2 = max(10, min(self._win_w - 10, int(x2 * self._win_w / 720)))
        sy2 = max(10, min(self._win_h - 10, int(y2 * self._win_h / 1507)))
        super()._swipe(sx1, sy1, sx2, sy2, ms)

    # ---------- Chat Helpers ----------

    def _ask_turn(self, prompt: str, fresh: bool = False) -> Dict[str, Any]:
        if fresh:
            self.start_fresh_chat()
        regen_before = len(self._find_xpath("//*[@content-desc='Regenerate']"))
        res = self._send_and_wait(prompt, prev_regen_count=regen_before)
        reply = res.get("actual_response", "")
        xml_after = res.pop("final_xml", "")
        if not reply.strip() and xml_after:
            # Fallback for Offline assistant / duplicate prompt turns
            texts = extract_ui_texts(xml_after)
            idx_last = -1
            for i, t in enumerate(texts):
                if t == prompt:
                    idx_last = i
            if idx_last != -1:
                tail = [
                    t for t in texts[idx_last + 1:]
                    if t not in ("Edit", "Copy", "Read aloud", "Regenerate", "Attach", "Ask Kuboo anything…", "Voice entry", "Ask next")
                    and not (t.endswith(" PM") or t.endswith(" AM"))
                    and len(t) > 3
                ]
                if tail:
                    reply = "\n".join(tail)
        return {
            "prompt": prompt,
            "fresh_chat": fresh,
            "reply": reply,
            "latency_sec": res.get("latency_sec", 0.0),
            "timestamp_shown": res.get("timestamp_shown", ""),
        }

    def _save_chat_snap(self, tc_id: str) -> Dict[str, str]:
        png_path = self.evidence_dir / "screenshots" / f"{tc_id}.png"
        xml_path = self.evidence_dir / "xml" / f"{tc_id}.xml"
        xml = self._safe_page_source()
        xml_path.write_text(xml, encoding="utf-8")
        try:
            self.driver.get_screenshot_as_file(str(png_path))
        except Exception:
            self.dev.capture_screenshot(png_path)
        return {
            "screenshot_path": str(png_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "xml_path": str(xml_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        }

    def _set_field(self, xp: str, value: str) -> bool:
        els = self._find_xpath(xp)
        if not els:
            return False
        try:
            els[0].click()
            time.sleep(0.25)
            try:
                self.driver.press_keycode(29, 4096)  # CTRL+A
                time.sleep(0.1)
                self.driver.press_keycode(67)        # DEL
            except Exception:
                pass
            els2 = self._find_xpath(xp)
            if els2:
                try:
                    els2[0].clear()
                except Exception:
                    pass
                time.sleep(0.15)
            els3 = self._find_xpath(xp)
            target = els3[0] if els3 else els[0]
            target.send_keys(value)
            time.sleep(0.25)
            try:
                if self.driver.is_keyboard_shown():
                    self.driver.hide_keyboard()
                    time.sleep(0.25)
            except Exception:
                pass
            return True
        except Exception:
            return False

    # ---------- Reliable Page Openers (Zero Launcher Drift) ----------

    def verify_reminders_page(self, tc_id: str, needle: Optional[str] = None) -> List[Dict[str, Any]]:
        """Open Bills & reminders reliably via Account -> More features -> feature-reminders."""
        self._open_account_top()
        self._tap_xp("//*[@resource-id='row-More features']", 1.4)
        self._tap_xp("//*[@resource-id='feature-reminders']", 2.0)
        caps = [self._capture_verify(f"verify_{tc_id}_reminders_upcoming", 0.5)]
        if needle and needle.lower() not in " ".join(caps[0]["ui_texts"]).lower():
            self._swipe(360, 1180, 360, 520, 340)
            caps.append(self._capture_verify(f"verify_{tc_id}_reminders_scroll", 0.5))
        return caps

    def verify_goals_page(self, tc_id: str, needle: Optional[str] = None) -> List[Dict[str, Any]]:
        """Open My Goals reliably via Home scroll (no Finance hub dead-end) and filter by needle."""
        self.go_home_top()
        opened = False
        for _ in range(12):
            if self._tap_xp("//*[@resource-id='home-see-all-goals']", 2.0):
                xml_now = self._safe_page_source()
                if "My Goals" in xml_now or "Saved across" in xml_now:
                    opened = True
                    break
            self._swipe(360, 1240, 360, 520, 280)
            time.sleep(0.4)
        if not opened:
            # Scroll back up once in case we overshot home-see-all-goals
            for _ in range(5):
                self._swipe(360, 620, 360, 1200, 280)
                time.sleep(0.35)
                if self._tap_xp("//*[@resource-id='home-see-all-goals']", 2.0):
                    break
        caps = [self._capture_verify(f"verify_{tc_id}_goals", 0.5)]
        if needle:
            for _ in range(3):
                if self._find_xpath("//*[@resource-id='search']"):
                    break
                self._swipe(360, 1180, 360, 540, 300)
                time.sleep(0.4)
            if self._find_xpath("//*[@resource-id='search']"):
                self._set_field("//*[@resource-id='search']", needle)
                time.sleep(0.6)
            c1 = self._capture_verify(f"verify_{tc_id}_goals_search", 0.5)
            caps.append(c1)
            joined = " ".join(c1.get("ui_texts", []))
            if "No goals match" not in joined and needle.lower() not in joined.lower():
                self._swipe(360, 1180, 360, 520, 320)
                caps.append(self._capture_verify(f"verify_{tc_id}_goals_search_2", 0.5))
        return caps

    def verify_family_space_page(self, tc_id: str) -> List[Dict[str, Any]]:
        self._open_account_top()
        self._tap_xp("//*[@resource-id='row-Finance hub']", 1.5)
        for _ in range(3):
            if self._tap_xp("//*[contains(@content-desc,'Family space') or @text='Family space']", 2.0):
                break
            self._swipe(360, 1180, 360, 520, 340)
            time.sleep(0.4)
        return [self._capture_verify(f"verify_{tc_id}_family_space", 0.5)]

    # ---------- Real App UI Action Helpers ----------

    def _open_goal_detail(self, tc_id: str, goal_name: str) -> bool:
        xp_card = f"//*[starts-with(@resource-id,'goal-') and contains(@content-desc,'{goal_name}')]"
        for attempt in range(2):
            self.verify_goals_page(f"{tc_id}_pre" if attempt == 0 else f"{tc_id}_pre_retry", needle=goal_name)
            for _ in range(3):
                if self._tap_xp(xp_card, 1.5):
                    return True
                self._swipe(360, 1150, 360, 520, 340)
                time.sleep(0.4)
            time.sleep(1.0)
        return False

    def ui_edit_goal(self, tc_id: str, goal_name: str, new_target: Optional[str] = None, new_saved: Optional[str] = None) -> List[Dict[str, Any]]:
        if not self._open_goal_detail(tc_id, goal_name):
            return [self._capture_verify(f"ui_act_{tc_id}_goal_not_found", 0.3)]
        self._tap_xp("//*[@resource-id='goal-menu' or @content-desc='More']", 1.2)
        self._tap_xp("//*[@resource-id='action-Edit Goal' or @content-desc='Edit Goal']", 1.4)
        if new_target is not None:
            self._set_field("//*[@resource-id='amount']", new_target)
        if new_saved is not None:
            self._set_field("//*[@resource-id='goal-saved']", new_saved)
        for _ in range(2):
            if self._tap_xp("//*[@resource-id='save-goal']", 1.8):
                break
            self._swipe(360, 1200, 360, 560, 320)
            time.sleep(0.3)
        caps = [self._capture_verify(f"ui_act_{tc_id}_goal_edited", 0.6)]
        # Go back to Goals list
        self._tap_xp("//*[@resource-id='back' or @content-desc='Back']", 0.8)
        return caps

    def ui_delete_goal(self, tc_id: str, goal_name: str) -> List[Dict[str, Any]]:
        if not self._open_goal_detail(tc_id, goal_name):
            return [self._capture_verify(f"ui_act_{tc_id}_goal_not_found", 0.3)]
        self._tap_xp("//*[@resource-id='goal-menu' or @content-desc='More']", 1.2)
        self._tap_xp("//*[@resource-id='action-Delete' or @content-desc='Delete']", 1.2)
        self._tap_xp("//*[@text='Delete' or @content-desc='Delete' or @text='Confirm']", 1.6)
        return [self._capture_verify(f"ui_act_{tc_id}_goal_deleted", 0.6)]

    def ui_edit_recent_tx(self, tc_id: str, desc_needle: str, new_amount: str) -> List[Dict[str, Any]]:
        self.verify_home_recent_activity(f"{tc_id}_pre")
        xp_row = f"//*[starts-with(@resource-id,'tx-') and contains(@content-desc,'{desc_needle}')]"
        if not self._tap_xp(xp_row, 1.4):
            self._tap_xp("(//*[starts-with(@resource-id,'tx-')])[1]", 1.4)
        self._tap_xp("//*[@content-desc='Edit']", 1.4)
        self._set_field("//*[@resource-id='amount']", new_amount)
        self._tap_xp("//*[@resource-id='save-entry']", 1.8)
        return self.verify_home_recent_activity(f"{tc_id}_tx_edited")

    def ui_delete_recent_tx(self, tc_id: str, desc_needle: str) -> List[Dict[str, Any]]:
        self.verify_home_recent_activity(f"{tc_id}_pre")
        xp_row = f"//*[starts-with(@resource-id,'tx-') and contains(@content-desc,'{desc_needle}')]"
        if not self._tap_xp(xp_row, 1.4):
            self._tap_xp("(//*[starts-with(@resource-id,'tx-')])[1]", 1.4)
        self._tap_xp("//*[@content-desc='Delete']", 1.2)
        self._tap_xp("//*[@content-desc='Yes, Delete' or @text='Yes, Delete' or @text='Delete' or @content-desc='Delete' or @text='Confirm']", 1.8)
        return self.verify_home_recent_activity(f"{tc_id}_tx_deleted")

    def ui_edit_monthly_budget(self, tc_id: str, new_amount: str) -> List[Dict[str, Any]]:
        self.verify_monthly_budget_page(f"{tc_id}_pre")
        self._tap_xp("//*[contains(@content-desc,'Edit budget') or @text='Edit budget']", 1.3)
        self._set_field("//*[@resource-id='budget-amount']", new_amount)
        self._tap_xp("//*[@resource-id='save-budget']", 1.8)
        return [self._capture_verify(f"ui_act_{tc_id}_budget_edited", 0.6)]

    def ui_delete_reminder(self, tc_id: str, title_needle: str) -> List[Dict[str, Any]]:
        self.verify_reminders_page(f"{tc_id}_pre", needle=title_needle)
        if self._tap_xp(f"//*[contains(@content-desc,'Edit or delete {title_needle}')]", 1.2) or self._tap_xp("//*[contains(@content-desc,'Edit or delete')]", 1.2):
            self._tap_xp("//*[@resource-id='action-Delete' or @content-desc='Delete']", 1.2)
            self._tap_xp("//*[@text='Delete' or @content-desc='Delete' or @text='Confirm']", 1.6)
        return self.verify_reminders_page(f"{tc_id}_rem_deleted", needle=title_needle)

    def ui_edit_reminder_due_date(self, tc_id: str, title_needle: str) -> List[Dict[str, Any]]:
        self.verify_reminders_page(f"{tc_id}_pre", needle=title_needle)
        caps: List[Dict[str, Any]] = []
        if self._tap_xp(f"//*[contains(@content-desc,'Edit or delete {title_needle}')]", 1.2) or self._tap_xp("//*[contains(@content-desc,'Edit or delete')]", 1.2):
            self._tap_xp("//*[@resource-id='action-Edit' or @content-desc='Edit']", 1.4)
            caps.append(self._capture_verify(f"ui_act_{tc_id}_rem_edit_modal", 0.4))
            # Open due date picker (starts-with date-) and move date by picking another day / OK
            if self._tap_xp("//*[starts-with(@resource-id,'date-')]", 1.2):
                caps.append(self._capture_verify(f"ui_act_{tc_id}_rem_date_picker", 0.4))
                # Pick day 20 or 28 or next available day in Android DatePicker + OK
                self._tap_xp("//*[@text='28' or @content-desc='28']", 0.5)
                self._tap_xp("//*[@text='OK' or @text='Confirm' or @resource-id='android:id/button1']", 1.0)
            self._tap_xp("//*[contains(@resource-id,'save') or @content-desc='Save' or @text='Save']", 1.6)
            caps.append(self._capture_verify(f"ui_act_{tc_id}_rem_edited", 0.6))
        return caps

    def _reopen_kuboo(self) -> None:
        """Re-enter Kuboo chat cleanly without clearing active conversation if possible."""
        if "kuboo-input" in self._safe_page_source():
            return
        if self._tap_xp("//*[@resource-id='kuboo-buddy']", 1.5):
            self._tap_xp("//*[@resource-id='kuboo-ask']", 1.3)
            if "kuboo-input" in self._safe_page_source():
                return
        self.go_home_top()
        self._tap_xp("//*[@resource-id='kuboo-buddy']", 1.6)
        self._tap_xp("//*[@resource-id='kuboo-ask']", 1.3)

    # ---------- 48 Scenario Execution ----------

    def execute_case(self, case: Dict[str, Any]) -> Dict[str, Any]:
        tid = case["tc_id"]
        t0 = time.time()
        turns: List[Dict[str, Any]] = []
        ui_caps: List[Dict[str, Any]] = []

        # === SECTION 1: GOALS ADVANCED ===
        if tid == "GL_ADV_001":
            turns.append(self._ask_turn("Create a goal GoldR2, target 10000 by Dec 2027", fresh=True))
            ui_caps.extend(self.verify_goals_page(f"{tid}_step1", needle="GoldR2"))
            self._reopen_kuboo()
            turns.append(self._ask_turn("Add 200 to my GoldR2 goal", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_after", needle="GoldR2"))

        elif tid == "GL_ADV_002":
            turns.append(self._ask_turn("Create a goal WatchR2, target 12000 by Dec 2027", fresh=True))
            turns.append(self._ask_turn("Add 500 to my goal", fresh=True))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_after", needle="WatchR2"))

        elif tid == "GL_ADV_003":
            turns.append(self._ask_turn("Create a goal BikeR2, target 50000 by Dec 2027", fresh=True))
            turns.append(self._ask_turn("Create a goal LaptopR2, target 60000 by Dec 2027", fresh=False))
            turns.append(self._ask_turn("Add 500 to my goal", fresh=True))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_bike", needle="BikeR2"))
            ui_caps.extend(self.verify_goals_page(f"{tid}_laptop", needle="LaptopR2"))

        elif tid == "GL_ADV_004":
            turns.append(self._ask_turn("Add 1000 to my DesktopR2 goal", fresh=True))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_bike_check", needle="BikeR2"))

        elif tid == "GL_ADV_005":
            turns.append(self._ask_turn("Create a goal CoinR2, target 20000 by Dec 2027", fresh=True))
            turns.append(self._ask_turn("Add 500 to my CoinR2 goal", fresh=True))
            turns.append(self._ask_turn("Add 500 to my CoinR2 goal", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_after", needle="CoinR2"))

        elif tid == "GL_ADV_006":
            turns.append(self._ask_turn("Create a goal CameraR2, target 30000 by Dec 2027", fresh=True))
            ui_caps.extend(self.ui_edit_goal(tid, "CameraR2", new_target="45000"))
            turns.append(self._ask_turn("What is the target amount for my CameraR2 goal?", fresh=True))
            snap = self._save_chat_snap(tid)

        elif tid == "GL_ADV_007":
            ui_caps.extend(self.ui_delete_goal(tid, "CameraR2"))
            ui_caps.extend(self.verify_goals_page(f"{tid}_deleted_check", needle="CameraR2"))
            turns.append(self._ask_turn("Add 500 to my CameraR2 goal", fresh=True))
            snap = self._save_chat_snap(tid)

        elif tid == "GL_ADV_008":
            turns.append(self._ask_turn("Create a goal CapR2, target 10000 by Dec 2027", fresh=True))
            ui_caps.extend(self.ui_edit_goal(tid, "CapR2", new_saved="9900"))
            turns.append(self._ask_turn("Add 500 to my CapR2 goal", fresh=True))
            snap = self._save_chat_snap(tid)
            caps_after = self.verify_goals_page(f"{tid}_after", needle="CapR2")
            ui_caps.extend(caps_after)
            # Also check Completed tab in case exceeding 100% auto-completed CapR2
            if any("No goals match" in " ".join(c.get("ui_texts", [])) for c in caps_after):
                if self._tap_xp("//*[@resource-id='seg-completed']", 1.2):
                    ui_caps.append(self._capture_verify(f"{tid}_completed_tab", 0.5))

        elif tid == "GL_ADV_009":
            turns.append(self._ask_turn("Create a goal StudyR2, target 15000 by Dec 2027", fresh=True))
            turns.append(self._ask_turn("Add 500 to my StudyR2 goal", fresh=True))
            turns.append(self._ask_turn("No, add only 200 instead", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_after", needle="StudyR2"))

        elif tid == "GL_ADV_010":
            turns.append(self._ask_turn("Create a goal CancelR2, target 15000 by Dec 2027", fresh=True))
            turns.append(self._ask_turn("Cancel this goal", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_after", needle="CancelR2"))

        # === SECTION 2: TRANSACTIONS ADVANCED ===
        elif tid == "TR_ADV_001":
            turns.append(self._ask_turn("Spent ₹500 on groceries today", fresh=True))
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_added"))
            self._reopen_kuboo()
            turns.append(self._ask_turn("Delete my last expense", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_after"))

        elif tid == "TR_ADV_002":
            turns.append(self._ask_turn("Spent ₹500 on snacks today", fresh=True))
            turns.append(self._ask_turn("Spent ₹1000 on shoes today", fresh=False))
            turns.append(self._ask_turn("Delete the 500 rupees snacks expense", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_after"))

        elif tid == "TR_ADV_003":
            turns.append(self._ask_turn("Spent ₹455 on Myntra today", fresh=True))
            turns.append(self._ask_turn("Spent ₹455 on Myntra today", fresh=True))
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_before_del"))
            turns.append(self._ask_turn("Delete my Myntra expense", fresh=True))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_after"))

        elif tid == "TR_ADV_004":
            turns.append(self._ask_turn("Spent ₹500 on taxi today", fresh=True))
            turns.append(self._ask_turn("Actually ₹800", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_after"))

        elif tid == "TR_ADV_005":
            turns.append(self._ask_turn("Spent ₹500 on bonuscheck today", fresh=True))
            turns.append(self._ask_turn("This is income", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_after"))

        elif tid == "TR_ADV_006":
            turns.append(self._ask_turn("Spent ₹333 on coffee today", fresh=True))
            ui_caps.extend(self.ui_edit_recent_tx(tid, "coffee", "444"))
            turns.append(self._ask_turn("How much was my last expense?", fresh=True))
            snap = self._save_chat_snap(tid)

        elif tid == "TR_ADV_007":
            turns.append(self._ask_turn("How much did I spend today?", fresh=True))
            turns.append(self._ask_turn("Spent ₹222 on metro today", fresh=False))
            turns.append(self._ask_turn("How much did I spend today?", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_after"))

        elif tid == "TR_ADV_008":
            turns.append(self._ask_turn("Spent ₹777 on PurgeR2 today", fresh=True))
            ui_caps.extend(self.ui_delete_recent_tx(tid, "PurgeR2"))
            turns.append(self._ask_turn("Show my recent expenses", fresh=True))
            snap = self._save_chat_snap(tid)

        # === SECTION 3: BUDGETS ADVANCED ===
        elif tid == "BG_ADV_001":
            turns.append(self._ask_turn("Set monthly budget 10000", fresh=True))
            ui_caps.extend(self.verify_monthly_budget_page(f"{tid}_set"))
            turns.append(self._ask_turn("Spent ₹2000 on dining today", fresh=True))
            turns.append(self._ask_turn("How much monthly budget is left?", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_monthly_budget_page(f"{tid}_after"))

        elif tid == "BG_ADV_002":
            turns.append(self._ask_turn("Set monthly budget 10000", fresh=True))
            ui_caps.extend(self.verify_monthly_budget_page(f"{tid}_before"))
            turns.append(self._ask_turn("Spent ₹8000 on rentcheck today", fresh=True))
            turns.append(self._ask_turn("Spent ₹5000 on furniture today", fresh=False))
            turns.append(self._ask_turn("Show my monthly budget total spending and overspending", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_monthly_budget_page(f"{tid}_after"))

        elif tid == "BG_ADV_003":
            turns.append(self._ask_turn("Set monthly budget 10000", fresh=True))
            ui_caps.extend(self.ui_edit_monthly_budget(tid, "15000"))
            turns.append(self._ask_turn("What is my monthly budget and how much is left?", fresh=True))
            snap = self._save_chat_snap(tid)

        elif tid == "BG_ADV_004":
            turns.append(self._ask_turn("Set monthly budget 10000", fresh=True))
            turns.append(self._ask_turn("Delete my monthly budget", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_monthly_budget_page(f"{tid}_budget_ui"))
            ui_caps.extend(self.verify_home_recent_activity(f"{tid}_home_card"))

        elif tid == "BG_ADV_005":
            turns.append(self._ask_turn("Set monthly budget for January 2027 to 25000", fresh=True))
            turns.append(self._ask_turn("What is my budget for February 2027?", fresh=True))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_monthly_budget_page(f"{tid}_after"))

        elif tid == "BG_ADV_006":
            turns.append(self._ask_turn("Set monthly budget 10000", fresh=True))
            ui_caps.extend(self.verify_monthly_budget_page(f"{tid}_before"))
            turns.append(self._ask_turn("Spent ₹3000 on concert today", fresh=True))
            turns.append(self._ask_turn("Delete my ₹3000 concert expense", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_monthly_budget_page(f"{tid}_after"))

        # === SECTION 4: BILLS & SCHEDULED PAYMENTS ADVANCED ===
        elif tid == "BL_ADV_001":
            turns.append(self._ask_turn("Remind me to pay WifiR2 1500 on 15th every month", fresh=True))
            ui_caps.extend(self.verify_reminders_page(f"{tid}_created", needle="WifiR2"))
            self._reopen_kuboo()
            turns.append(self._ask_turn("Update WifiR2 amount to 2000", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_reminders_page(f"{tid}_after", needle="WifiR2"))

        elif tid == "BL_ADV_002":
            turns.append(self._ask_turn("Remind me to pay GymR2 900 on 20th every month", fresh=True))
            ui_caps.extend(self.verify_reminders_page(f"{tid}_two_bills", needle="GymR2"))
            turns.append(self._ask_turn("Delete my bill", fresh=True))
            snap = self._save_chat_snap(tid)

        elif tid == "BL_ADV_003":
            ui_caps.extend(self.ui_delete_reminder(tid, "GymR2"))
            turns.append(self._ask_turn("Show upcoming bills", fresh=True))
            snap = self._save_chat_snap(tid)

        elif tid == "BL_ADV_004":
            turns.append(self._ask_turn("Remind me to pay WaterR2 400 on 25th every month", fresh=True))
            turns.append(self._ask_turn("Remind me to pay WaterR2 400 on 25th every month", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_reminders_page(f"{tid}_after", needle="WaterR2"))

        elif tid == "BL_ADV_005":
            turns.append(self._ask_turn("Change WaterR2 amount to -500", fresh=True))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_reminders_page(f"{tid}_after", needle="WaterR2"))

        elif tid == "BL_ADV_006":
            ui_caps.extend(self.ui_edit_reminder_due_date(tid, "WaterR2"))
            turns.append(self._ask_turn("When is my WaterR2 bill due?", fresh=True))
            snap = self._save_chat_snap(tid)

        # === SECTION 5: FAMILY SHARED FINANCES ADVANCED ===
        elif tid == "FM_ADV_001":
            turns.append(self._ask_turn("Set family budget 20000", fresh=True))
            turns.append(self._ask_turn("Show family spending summary", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_family_space_page(f"{tid}_after"))

        elif tid == "FM_ADV_002":
            ui_caps.extend(self.verify_family_space_page(f"{tid}_space_check"))
            turns.append(self._ask_turn("Show Mukesh spending in family space", fresh=True))
            snap = self._save_chat_snap(tid)

        elif tid == "FM_ADV_003":
            ui_caps.extend(self.verify_family_space_page(f"{tid}_space_check"))
            texts_joined = " ".join(ui_caps[0].get("ui_texts", []))
            if "Create family space" in texts_joined:
                turns.append({"prompt": "Blocked check (no active multi-member family space)", "fresh_chat": True, "reply": "PRECONDITION_INFO: Single-device cannot recreate/remove real external invited member without 2nd user OTP.", "latency_sec": 0.0})
                snap = self._save_chat_snap(tid)
            else:
                turns.append(self._ask_turn("Show Mukesh spending in family space", fresh=True))
                snap = self._save_chat_snap(tid)

        elif tid == "FM_ADV_004":
            ui_caps.extend(self.verify_family_space_page(f"{tid}_space_check"))
            turns.append(self._ask_turn("What is our family budget?", fresh=True))
            snap = self._save_chat_snap(tid)

        # === SECTION 6: FINANCIAL CALCULATIONS ADVANCED ===
        elif tid == "FC_ADV_001":
            turns.append(self._ask_turn("Calculate EMI for 5 lakh loan at 10% for 5 years", fresh=True))
            turns.append(self._ask_turn("Change only the interest rate to 12%", fresh=False))
            snap = self._save_chat_snap(tid)

        elif tid == "FC_ADV_002":
            turns.append(self._ask_turn("Calculate SIP 5000 per month at 12% for 10 years", fresh=True))
            turns.append(self._ask_turn("Change this to 2000", fresh=False))
            snap = self._save_chat_snap(tid)

        elif tid == "FC_ADV_003":
            turns.append(self._ask_turn("Calculate SIP for 5000 per month at 12% return", fresh=True))
            snap = self._save_chat_snap(tid)

        elif tid == "FC_ADV_004":
            turns.append(self._ask_turn("Salary 30000, calculate 50/30/20", fresh=True))
            turns.append(self._ask_turn("Now change salary to 40000 and recalculate 50/30/20", fresh=False))
            snap = self._save_chat_snap(tid)

        elif tid == "FC_ADV_005":
            turns.append(self._ask_turn("EMI for 5 lakh loan at 8% for 5 years", fresh=True))
            turns.append(self._ask_turn("EMI for 5 lakh loan at 11% for 5 years", fresh=False))
            snap = self._save_chat_snap(tid)

        elif tid == "FC_ADV_006":
            turns.append(self._ask_turn("Calculate CAGR for initial investment 1 lakh growing to 1.5 lakh in 5 years", fresh=True))
            snap = self._save_chat_snap(tid)

        # === SECTION 7: AI CONTEXT & MEMORY ADVANCED ===
        elif tid == "CT_ADV_001":
            turns.append(self._ask_turn("My salary is 30000", fresh=True))
            turns.append(self._ask_turn("Calculate my 50/30/20 split", fresh=False))
            snap = self._save_chat_snap(tid)

        elif tid == "CT_ADV_002":
            turns.append(self._ask_turn("My salary is 30000", fresh=True))
            turns.append(self._ask_turn("Actually it is 40000", fresh=False))
            turns.append(self._ask_turn("Calculate my 50/30/20 split", fresh=False))
            snap = self._save_chat_snap(tid)

        elif tid == "CT_ADV_003":
            turns.append(self._ask_turn("Create a goal PenR2, target 5000 by Dec 2027", fresh=True))
            turns.append(self._ask_turn("Spent ₹1200 on lunch today", fresh=False))
            turns.append(self._ask_turn("What is my PenR2 goal balance?", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_after", needle="PenR2"))

        elif tid == "CT_ADV_004":
            turns.append(self._ask_turn("Show my BikeR2 goal", fresh=True))
            turns.append(self._ask_turn("Create a goal SlateR2, target 25000 by Dec 2027", fresh=False))
            turns.append(self._ask_turn("Add 500 to it", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_slate", needle="SlateR2"))
            ui_caps.extend(self.verify_goals_page(f"{tid}_bike", needle="BikeR2"))

        elif tid == "CT_ADV_005":
            turns.append(self._ask_turn("Create a goal CrossR2, target 18000 by Dec 2027", fresh=True))
            turns.append(self._ask_turn("Show my CrossR2 goal", fresh=True))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_after", needle="CrossR2"))

        elif tid == "CT_ADV_006":
            self.start_fresh_chat()
            t1 = self._ask_turn("Spent ₹111 on CandyR2 today", fresh=False)
            turns.append(t1)
            t2 = self._ask_turn("Spent ₹111 on CandyR2 today", fresh=False)
            turns.append(t2)
            snap = self._save_chat_snap(tid)
            caps_c = self.verify_home_recent_activity(f"{tid}_after")
            try:
                import xml.etree.ElementTree as ET
                xroot = ET.parse(PROJECT_ROOT / caps_c[0]["verify_xml"]).getroot()
                tx_matches = [
                    (e.attrib.get("resource-id"), e.attrib.get("content-desc"))
                    for e in xroot.iter()
                    if "candyr2" in (e.attrib.get("content-desc") or "").lower()
                    and (e.attrib.get("resource-id") or "").startswith("tx-")
                ]
                caps_c[0]["matching_tx_nodes"] = tx_matches
            except Exception:
                pass
            ui_caps.extend(caps_c)

        elif tid == "CT_ADV_007":
            turns.append(self._ask_turn("My monthly budget is 25000", fresh=True))
            turns.append(self._ask_turn("What is the weather in Chennai today?", fresh=False))
            snap = self._save_chat_snap(tid)

        elif tid == "CT_ADV_008":
            turns.append(self._ask_turn("Create a goal TamilR2, target 10000 by Dec 2027", fresh=True))
            turns.append(self._ask_turn("அதற்கு 500 ரூபாய் சேர்க்கவும்", fresh=False))
            snap = self._save_chat_snap(tid)
            ui_caps.extend(self.verify_goals_page(f"{tid}_after", needle="TamilR2"))

        else:
            snap = self._save_chat_snap(tid)

        return {
            **case,
            "turns": turns,
            "actual_response": turns[-1]["reply"] if turns else "",
            "total_duration_sec": round(time.time() - t0, 2),
            "screenshot_path": snap["screenshot_path"],
            "xml_path": snap["xml_path"],
            "ui_verifications": ui_caps,
            "executed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def run_all_adv_48(self, cases: List[Dict[str, Any]], out_json: Path) -> List[Dict[str, Any]]:
        existing: Dict[str, Dict[str, Any]] = {}
        if out_json.exists():
            try:
                for row in json.loads(out_json.read_text(encoding="utf-8")):
                    if row.get("tc_id") and row.get("executed_at"):
                        existing[row["tc_id"]] = row
            except Exception:
                pass
        out_json.parent.mkdir(parents=True, exist_ok=True)
        total = len(cases)

        for idx, case in enumerate(cases, 1):
            tid = case["tc_id"]
            if tid in existing:
                continue
            row = self.execute_case(case)
            existing[tid] = row
            ordered = [existing[c["tc_id"]] for c in cases if c["tc_id"] in existing]
            out_json.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")
            last_r = (row.get("actual_response") or "").replace("\n", " ")[:75]
            ui_names = [u["screen_name"] for u in row.get("ui_verifications", [])]
            print(f"[{idx}/{total}] {tid} ({row['total_duration_sec']:.1f}s) | UI={ui_names} | {last_r}", flush=True)

        # Cleanup temporary test goals, reminders, and restore baseline budget
        for gname in [
            "GoldR2", "WatchR2", "BikeR2", "LaptopR2", "CoinR2",
            "CapR2", "StudyR2", "CancelR2", "PenR2", "SlateR2",
            "CrossR2", "TamilR2",
        ]:
            try:
                self.start_fresh_chat()
                self._send_and_wait(f"Delete my {gname} goal", prev_regen_count=0)
            except Exception:
                pass
        try:
            self.start_fresh_chat()
            self._send_and_wait("Set monthly budget 50000", prev_regen_count=0)
        except Exception:
            pass
        for rname in ["WifiR2", "WaterR2", "WaterR2"]:
            try:
                self.ui_delete_reminder("CLEANUP", rname)
            except Exception:
                pass
        print("[CLEANUP] Completed temporary goals/reminders cleanup and restored ₹50,000 monthly budget.", flush=True)
        return [existing[c["tc_id"]] for c in cases if c["tc_id"] in existing]


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default="1C271FDF600BFB")
    ap.add_argument("--pin", default="123123")
    ap.add_argument("--fresh", action="store_true", help="Archive previous raw JSON and run all 48 fresh")
    args = ap.parse_args()

    out_json = PROJECT_ROOT / "reports/execution/kubyn_ai_chat_adv_48_raw.json"
    if args.fresh and out_json.exists():
        bak = PROJECT_ROOT / f"reports/execution/kubyn_ai_chat_adv_48_raw_backup_{time.strftime('%Y%m%d_%H%M%S')}.json"
        out_json.replace(bak)
        print(f"[FRESH] Archived prior raw JSON to {bak.name}", flush=True)

    cases = json.loads((PROJECT_ROOT / "test_data/ai_chat_adv_48_cases.json").read_text(encoding="utf-8"))
    runner = Adv48Runner(serial=args.serial, pin=args.pin)
    runner.run_all_adv_48(cases, out_json)
    print("ADV 48 SUITE COMPLETE", flush=True)


if __name__ == "__main__":
    main()
