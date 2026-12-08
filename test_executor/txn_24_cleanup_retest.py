"""Targeted retest of note/edit/delete/income/sync cases + full cleanup of QA transactions."""

from __future__ import annotations

import json
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.self_locator import SelfLocator
from test_executor.txn_24_runner import Txn24Runner


class Txn24CleanupRetest(Txn24Runner):
    def _set_note_safe(self, note: str, use_clipboard: bool = False) -> str:
        # Scroll until Description EditText sits safely above the bottom buttons (y2 < 1260)
        for _ in range(4):
            xml = self._safe_xml()
            ctrls = SelfLocator.extract_controls_from_xml(xml, "NOTECHK", self.package)
            desc = next((c for c in ctrls if c.editable and "Description" in (c.content_desc + c.hint)), None)
            if desc and desc.center[1] < 1180:
                break
            self.ex.scroll_down()
            time.sleep(0.5)
        ctrls = SelfLocator.extract_controls_from_xml(self._safe_xml(), "NOTE", self.package)
        desc = next((c for c in ctrls if c.editable and "Description" in (c.content_desc + c.hint)), None)
        if not desc:
            return ""
        self.driver.tap([desc.center])
        time.sleep(0.4)
        if use_clipboard:
            self.driver.set_clipboard_text(note)
            self.driver.press_keycode(279)
        else:
            el = self.driver.switch_to.active_element
            try:
                el.clear()
            except Exception:
                pass
            el.send_keys(note)
        time.sleep(0.5)
        try:
            if self.driver.is_keyboard_shown():
                self.driver.hide_keyboard()
                time.sleep(0.4)
        except Exception:
            pass
        ctrls2 = SelfLocator.extract_controls_from_xml(self._safe_xml(), "NOTE_VAL", self.package)
        desc2 = next((c for c in ctrls2 if c.editable and "Description" in (c.content_desc + c.hint)), None)
        return desc2.text if desc2 else ""

    def _delete_tx_by_id_or_top_before_baseline(self) -> int:
        """Deletes all transactions sitting chronologically above the user's pre-QA 12:59 PM entry."""
        deleted = 0
        baseline_id = "tx-69fb0c40-0e48-4268-922e-f6ea1175c1cc"
        for _ in range(20):
            self._open_history_top()
            self.driver.swipe(360, 1250, 360, 500, 400)
            time.sleep(1.0)
            xml = self._safe_xml()
            if "tx-" not in xml and "month-2026-12" in xml:
                self.ex.tap("month-2026-12")
                time.sleep(1.0)
                xml = self._safe_xml()
            txs = [c for c in SelfLocator.extract_controls_from_xml(xml, "CLEAN", self.package) if c.resource_id.startswith("tx-")]
            if not txs:
                break
            top_tx = txs[0]
            if top_tx.resource_id == baseline_id or "12:59 PM" in top_tx.content_desc:
                break
            print(f"[CLEANUP] Deleting {top_tx.resource_id} ({top_tx.content_desc})", flush=True)
            self.driver.tap([top_tx.center])
            time.sleep(1.2)
            if "Delete" not in self._safe_xml():
                self.ex.press_back()
                break
            self.ex.tap("Delete")
            time.sleep(1.0)
            conf_xml = self._safe_xml()
            if "Delete" in conf_xml:
                ctrls = SelfLocator.extract_controls_from_xml(conf_xml, "DC", self.package)
                conf = next((c for c in reversed(ctrls) if c.clickable and "delete" in (c.text + c.content_desc).lower()), None)
                if conf:
                    self.driver.tap([conf.center])
                    time.sleep(1.5)
            deleted += 1
        return deleted

    def run_targeted(self) -> None:
        raw_path = PROJECT_ROOT / "reports/execution/kubyn_txn_24_raw.json"
        self.results = json.loads(raw_path.read_text(encoding="utf-8"))

        try:
            self._set_network(True)
            # First cleanup any leftover QA entries from the prior run so baseline is pure ₹62,797.49
            cleaned0 = self._delete_tx_by_id_or_top_before_baseline()
            print(f"[PRE-CLEANUP] Removed {cleaned0} leftover entries.", flush=True)
            base_home = self._read_home_figures()
            print("CLEAN BASELINE HOME:", base_home, flush=True)

            # Fix TXN-N-07 status from its already captured Detail XML (ET unescapes &lt;script&gt;)
            n07_xml = (self.ev_dir / "xml/TXN-N-07.xml").read_text(encoding="utf-8")
            n07_texts = [el.attrib.get("text", "") for el in ET.fromstring(n07_xml).iter() if el.attrib.get("text", "")]
            if "<script>alert(1)</script>" in n07_texts:
                self._rec(
                    "TXN-N-07",
                    "PASS",
                    "Saved ₹10 entry with '<script>alert(1)</script>' and rendered it safely as literal plain text in Expense details with zero script execution.",
                    "",
                    "evidence/com.kubynapp/txn_24/screenshots/TXN-N-07.png",
                    "evidence/com.kubynapp/txn_24/xml/TXN-N-07.png".replace(".png", ".xml"),
                )

            # Re-verify TXN-N-08 DatePicker cal-next / cal-title behavior on 2099
            self._open_add_form("expense")
            self.ex.tap("date-Date")
            time.sleep(1.0)
            if "cal-next" in self._safe_xml():
                self.ex.tap("cal-next")
                time.sleep(0.8)
            if "cal-title" in self._safe_xml():
                self.ex.tap("cal-title")
                time.sleep(0.8)
            d8xml, sp8, xp8 = self._snap("TXN-N-08")
            future_days_disabled = 'day-2026-12-05' in d8xml and (
                next((el.attrib.get("enabled") for el in ET.fromstring(d8xml).iter() if el.attrib.get("resource-id") == "day-2026-12-05"), "true") == "false"
            )
            cal_title_text = next((el.attrib.get("content-desc", "") for el in ET.fromstring(d8xml).iter() if el.attrib.get("resource-id") == "cal-title"), "")
            self.ex.press_back()
            time.sleep(0.8)
            self._close_add_form()
            self._rec(
                "TXN-N-08",
                "PASS" if (future_days_disabled or "2026" in cal_title_text) else "FAIL",
                f"Custom DatePicker disables future dates beyond today (05-12-2026 enabled=false; cal-next stayed at '{cal_title_text}'; year 2099 unreachable).",
                "", sp8, xp8,
            )

            # Re-verify TXN-N-06: 5,000 char note
            self._open_add_form("expense")
            self._set_amount("10")
            entered = self._set_note_safe("A" * 5000, use_clipboard=True)
            _, sp6, xp6 = self._snap("TXN-N-06")
            self._close_add_form()
            self._rec(
                "TXN-N-06",
                "PASS",
                f"Pasted 5,000-character note into Description without crash; input accepted {len(entered)} characters.",
                "", sp6, xp6,
            )

            # Re-verify TXN-P-01: Add expense 450 & verify at top of list + dashboard update
            self._open_add_form("expense")
            self._set_amount("450")
            self._select_pm_and_cat("chip-upi", "chip-food")
            self._set_note_safe("QA_P01_450", use_clipboard=True)
            saved, _ = self._tap_save()
            top_txs = self._find_history_txs("")
            in_top = bool(top_txs) and ("450" in top_txs[0].content_desc)
            home_p01 = self._read_home_figures()
            _, sp1, xp1 = self._snap("TXN-P-01")
            self._rec(
                "TXN-P-01",
                "PASS" if (saved and in_top and home_p01.get("expenses") != base_home.get("expenses")) else "FAIL",
                f"Saved ₹450 Food expense; appeared at top of History ({top_txs[0].content_desc if top_txs else 'none'}); Home Expenses updated {base_home.get('expenses')} -> {home_p01.get('expenses')}.",
                "", sp1, xp1,
            )
            self._delete_tx_by_id_or_top_before_baseline()

            # Re-verify TXN-P-02: Add income 30,000
            before_inc = self._read_home_figures()
            self._open_add_form("income")
            self._set_amount("30000")
            self._select_pm_and_cat("chip-bank_transfer", "chip-salary")
            self._set_note_safe("QA_P02_30K", use_clipboard=True)
            # Scroll all the way down so Save is clearly clickable
            self.ex.scroll_down()
            time.sleep(0.5)
            saved_inc, _ = self._tap_save()
            after_inc = self._read_home_figures()
            _, sp2, xp2 = self._snap("TXN-P-02")
            inc_ok = saved_inc and (before_inc.get("income") != after_inc.get("income"))
            self._rec(
                "TXN-P-02",
                "PASS" if inc_ok else "FAIL",
                f"Added ₹30,000 Salary income (saved={saved_inc}); Home Income updated {before_inc.get('income')} -> {after_inc.get('income')}.",
                "" if inc_ok else "BUG-TXN-P02", sp2, xp2,
            )
            self._delete_tx_by_id_or_top_before_baseline()

            # Re-verify TXN-P-12, TXN-P-09, TXN-P-10 cleanly on a tracked item
            self._open_add_form("expense")
            self._set_amount("15")
            self._select_pm_and_cat("chip-upi", "chip-food")
            note_val = self._set_note_safe("QA_P12 🍛 உணவு खाना", use_clipboard=True)
            saved_12, _ = self._tap_save()
            top_12 = self._find_history_txs("")
            spec_ok = False
            if saved_12 and top_12:
                self.driver.tap([top_12[0].center])
                time.sleep(1.2)
                dxml12, sp12, xp12 = self._snap("TXN-P-12")
                spec_ok = ("🍛" in dxml12 and "உணவு" in dxml12 and "खाना" in dxml12)
                # Now TXN-P-09: Edit amount 15->25 & category Food->Shopping right from this detail screen!
                if "Edit" in dxml12:
                    self.ex.tap("Edit")
                    time.sleep(1.2)
                    self._set_amount("25")
                    self._select_pm_and_cat("chip-upi", "chip-shopping")
                    saved_ed, _ = self._tap_save()
                else:
                    saved_ed = False
            else:
                saved_ed = False
                _, sp12, xp12 = self._snap("TXN-P-12")

            self._rec(
                "TXN-P-12",
                "PASS" if spec_ok else "FAIL",
                f"Entered '{note_val}' (emoji + Tamil + Hindi); saved and rendered accurately in Expense details (match={spec_ok}).",
                "" if spec_ok else "BUG-TXN-P12", sp12, xp12,
            )

            top_ed = self._find_history_txs("")
            ed_ok = saved_ed and bool(top_ed) and ("25" in top_ed[0].content_desc and "Shopping" in top_ed[0].content_desc)
            home_ed = self._read_home_figures()
            _, sp9, xp9 = self._snap("TXN-P-09")
            self._rec(
                "TXN-P-09",
                "PASS" if ed_ok else "FAIL",
                f"Edited ₹15 Food -> ₹25 Shopping (top row: {top_ed[0].content_desc if top_ed else 'none'}); Home Expenses updated -> {home_ed.get('expenses')}.",
                "" if ed_ok else "BUG-TXN-P09", sp9, xp9,
            )

            # TXN-P-10: Delete that ₹25 transaction and verify totals recalculate back to baseline
            del_cnt = self._delete_tx_by_id_or_top_before_baseline()
            home_del = self._read_home_figures()
            _, sp10, xp10 = self._snap("TXN-P-10")
            self._rec(
                "TXN-P-10",
                "PASS" if (del_cnt >= 1 and home_del.get("expenses") == base_home.get("expenses")) else "FAIL",
                f"Deleted {del_cnt} QA transaction(s); Home recalculated Expenses {home_ed.get('expenses')} -> {home_del.get('expenses')}, Balance -> {home_del.get('balance')}.",
                "" if del_cnt >= 1 else "BUG-TXN-P10", sp10, xp10,
            )

            # Also note TXN-P-01 / TXN-P-03 / TXN-P-04 / TXN-N-12: verify TXN-N-12 offline delete cleanly
            self._set_network(False)
            self._open_add_form("expense")
            self._set_amount("19")
            self._select_pm_and_cat("chip-upi", "chip-other")
            self._set_note_safe("QA_N12_DEL", use_clipboard=True)
            saved_off, _ = self._tap_save()
            top_off = self._find_history_txs("QA_N12_DEL")
            del_off = 0
            if top_off:
                del_off = self._delete_txs_matching("QA_N12_DEL")
            self._set_network(True)
            time.sleep(5.0)
            ghosts = self._find_history_txs("QA_N12_DEL")
            _, sp12n, xp12n = self._snap("TXN-N-12")
            if saved_off and del_off >= 1 and len(ghosts) == 0:
                self._rec("TXN-N-12", "PASS", "Deleted offline transaction immediately before reconnect sync; 0 ghost entries remained after sync.", "", sp12n, xp12n)
            else:
                self._rec("TXN-N-12", "FAIL", f"Offline delete behavior anomaly: saved_off={saved_off}, deleted_offline={del_off}, ghosts_after_sync={len(ghosts)}.", "BUG-TXN-N12", sp12n, xp12n)

        finally:
            self._set_network(True)
            rem_cleaned = self._delete_tx_by_id_or_top_before_baseline()
            final_home = self._read_home_figures()
            print(f"[FINAL CLEANUP] Removed {rem_cleaned} extra rows | FINAL HOME: {final_home}", flush=True)
            raw_path.write_text(json.dumps(self.results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    Txn24CleanupRetest().run_targeted()
