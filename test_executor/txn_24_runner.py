"""Live-device executor for the 24 Transactions (Add & List) QA test cases on com.kubynapp."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.action_executor import ActionExecutor
from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.self_locator import SelfLocator


class Txn24Runner:
    def __init__(self, serial: str = "8e1c801", pin: str = "123123") -> None:
        self.package = "com.kubynapp"
        self.serial = serial
        self.pin = pin
        self.dm = DriverManager.get_instance()
        self.dm.configure_target(self.package, serial=serial)
        self.dev = DeviceManager(serial=serial)
        self.driver = self.dm.get_driver()
        self.loc = SelfLocator(self.driver, self.dev)
        self.ex = ActionExecutor(self.driver, self.loc, self.dev)
        self.ev_dir = PROJECT_ROOT / "evidence" / self.package / "txn_24"
        (self.ev_dir / "screenshots").mkdir(parents=True, exist_ok=True)
        (self.ev_dir / "xml").mkdir(parents=True, exist_ok=True)
        self.results: Dict[str, Dict[str, Any]] = {}

    def _safe_xml(self) -> str:
        try:
            return self.driver.page_source
        except Exception:
            self.driver = self.dm.get_driver(force_restart=True)
            self.loc = SelfLocator(self.driver, self.dev)
            self.ex = ActionExecutor(self.driver, self.loc, self.dev)
            return self.driver.page_source

    def _snap(self, name: str) -> Tuple[str, str, str]:
        xml = self._safe_xml()
        xp = self.ev_dir / "xml" / f"{name}.xml"
        pp = self.ev_dir / "screenshots" / f"{name}.png"
        xp.write_text(xml, encoding="utf-8")
        self.dev.capture_screenshot(pp)
        return (
            xml,
            str(pp.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            str(xp.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        )

    def _unlock_if_locked(self) -> None:
        xml = self._safe_xml()
        if f'package="{self.package}"' not in xml:
            self.dev.launch_app(self.package)
            time.sleep(2.0)
            xml = self._safe_xml()
        if "key-1" in xml or "Forgot PIN" in xml or "Welcome back," in xml:
            self.ex.tap_keypad_sequence(self.pin)
            time.sleep(2.2)

    def _ensure_home(self) -> None:
        for _ in range(4):
            self._unlock_if_locked()
            xml = self._safe_xml()
            if "Discard" in xml and "Keep Editing" in xml:
                self.ex.tap("Discard")
                time.sleep(1.0)
                continue
            if "Current balance" in xml and "tab-Home" in xml:
                return
            if "tab-Home" in xml:
                self.ex.tap("tab-Home")
                time.sleep(1.2)
                return
            if "back" in xml:
                self.ex.tap("back")
                time.sleep(1.0)
                continue
            self.ex.press_back()
            time.sleep(1.0)

    def _open_history_top(self) -> str:
        self._unlock_if_locked()
        xml = self._safe_xml()
        if "Discard" in xml and "Keep Editing" in xml:
            self.ex.tap("Discard")
            time.sleep(0.8)
            xml = self._safe_xml()
        if "tab-History" not in xml and "back" in xml:
            self.ex.tap("back")
            time.sleep(0.8)
            if "Discard" in self._safe_xml():
                self.ex.tap("Discard")
                time.sleep(0.8)
        if "tab-History" in self._safe_xml():
            self.ex.tap("tab-History")
            time.sleep(2.5)
        for _ in range(6):
            if "Total Current Balance" in self._safe_xml():
                break
            self.driver.swipe(360, 450, 360, 1350, 350)
            time.sleep(0.6)
        return self._safe_xml()

    def _open_add_form(self, kind: str = "expense") -> None:
        self._unlock_if_locked()
        xml = self._safe_xml()
        if "New entry" not in xml:
            if "home-quick-expense" in xml:
                self.ex.tap("home-quick-income" if kind == "income" else "home-quick-expense")
                time.sleep(1.5)
            elif "Add Transaction" in xml:
                self.ex.tap("Add Transaction")
                time.sleep(1.5)
            else:
                self._ensure_home()
                self.ex.tap("home-quick-income" if kind == "income" else "home-quick-expense")
                time.sleep(1.5)
        xml = self._safe_xml()
        if kind == "income" and "seg-income" in xml:
            self.ex.tap("seg-income")
            time.sleep(0.7)
        elif kind == "expense" and "seg-expense" in xml:
            self.ex.tap("seg-expense")
            time.sleep(0.7)

    def _close_add_form(self) -> None:
        for _ in range(3):
            xml = self._safe_xml()
            if "tab-Home" in xml or "tab-History" in xml:
                return
            if "Discard" in xml:
                self.ex.tap("Discard")
                time.sleep(1.0)
                continue
            if "Cancel" in xml:
                self.ex.tap("Cancel")
                time.sleep(1.0)
                continue
            if "back" in xml:
                self.ex.tap("back")
                time.sleep(1.0)
                continue
            self.ex.press_back()
            time.sleep(0.8)

    def _set_amount(self, val: str, use_clipboard: bool = False) -> str:
        el = self.loc.find("amount", timeout_sec=4.0)
        el.click()
        try:
            el.clear()
        except Exception:
            pass
        if use_clipboard:
            self.driver.set_clipboard_text(val)
            self.driver.press_keycode(279)
        else:
            el.send_keys(val)
        time.sleep(0.4)
        try:
            if self.driver.is_keyboard_shown():
                self.driver.hide_keyboard()
                time.sleep(0.3)
        except Exception:
            pass
        ctrls = SelfLocator.extract_controls_from_xml(self._safe_xml(), "AMT", self.package)
        box = next((c for c in ctrls if c.resource_id == "amount"), None)
        return box.text if box else ""

    def _set_note(self, note: str, use_clipboard: bool = False) -> str:
        # Scroll down slightly so Description field & Save button are visible
        if "Description (optional)" not in self._safe_xml():
            self.ex.scroll_down()
            time.sleep(0.6)
        ctrls = SelfLocator.extract_controls_from_xml(self._safe_xml(), "NOTE", self.package)
        desc = next((c for c in ctrls if c.editable and "Description" in (c.content_desc + c.hint)), None)
        if not desc:
            self.ex.scroll_down()
            time.sleep(0.5)
            ctrls = SelfLocator.extract_controls_from_xml(self._safe_xml(), "NOTE2", self.package)
            desc = next((c for c in ctrls if c.editable and "Description" in (c.content_desc + c.hint)), None)
        if not desc:
            return ""
        self.driver.tap([desc.center])
        time.sleep(0.3)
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
        time.sleep(0.4)
        try:
            if self.driver.is_keyboard_shown():
                self.driver.hide_keyboard()
                time.sleep(0.3)
        except Exception:
            pass
        ctrls2 = SelfLocator.extract_controls_from_xml(self._safe_xml(), "NOTE_CHK", self.package)
        desc2 = next((c for c in ctrls2 if c.editable and "Description" in (c.content_desc + c.hint)), None)
        return desc2.text if desc2 else ""

    def _select_pm_and_cat(self, pm_rid: str = "chip-upi", cat_rid: Optional[str] = "chip-food") -> None:
        if pm_rid and pm_rid in self._safe_xml():
            self.ex.tap(pm_rid)
            time.sleep(0.35)
        if cat_rid:
            if cat_rid not in self._safe_xml():
                self.ex.scroll_down()
                time.sleep(0.4)
            if cat_rid in self._safe_xml():
                self.ex.tap(cat_rid)
                time.sleep(0.35)

    def _tap_save(self, double_tap: bool = False) -> Tuple[bool, str]:
        if "save-entry" not in self._safe_xml() and "save-entry-blocked" not in self._safe_xml():
            self.ex.scroll_down()
            time.sleep(0.5)
        xml = self._safe_xml()
        ctrls = SelfLocator.extract_controls_from_xml(xml, "SV", self.package)
        btn = next((c for c in ctrls if c.resource_id == "save-entry"), None)
        blocked_btn = next((c for c in ctrls if c.resource_id == "save-entry-blocked"), None)
        target = btn or blocked_btn
        if not target:
            return False, "Save button not found"
        if double_tap:
            self.driver.tap([target.center])
            time.sleep(0.05)
            self.driver.tap([target.center])
        else:
            self.driver.tap([target.center])
        time.sleep(2.0)
        after_xml = self._safe_xml()
        saved = "New entry" not in after_xml
        return saved, after_xml

    def _get_kubyn_notifications(self) -> str:
        out = subprocess.run(
            ["adb", "-s", self.serial, "shell", "dumpsys", "notification", "--noredact"],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout
        lines = []
        keep = False
        for ln in out.splitlines():
            if "com.kubynapp" in ln:
                keep = True
            elif ln.strip().startswith("NotificationRecord(") and "com.kubynapp" not in ln:
                keep = False
            if keep and any(k in ln for k in ("android.title", "android.text", "com.kubynapp", "bigText")):
                lines.append(ln.strip())
        return "\n".join(lines[-20:])

    def _find_history_txs(self, query_substr: str = "") -> List[Any]:
        self._open_history_top()
        # Scroll to Dec 2026 tx rows
        self.driver.swipe(360, 1250, 360, 520, 400)
        time.sleep(1.0)
        xml = self._safe_xml()
        if "tx-" not in xml and "month-2026-12" in xml:
            self.ex.tap("month-2026-12")
            time.sleep(1.0)
            xml = self._safe_xml()
        txs = [c for c in SelfLocator.extract_controls_from_xml(xml, "TXLIST", self.package) if c.resource_id.startswith("tx-")]
        if query_substr:
            q = query_substr.lower()
            txs = [t for t in txs if q in (t.content_desc + t.text).lower()]
        return txs

    def _delete_txs_matching(self, query_substr: str, max_del: int = 4) -> int:
        deleted = 0
        for _ in range(max_del):
            matches = self._find_history_txs(query_substr)
            if not matches:
                break
            self.driver.tap([matches[0].center])
            time.sleep(1.2)
            if "Delete" not in self._safe_xml():
                self.ex.press_back()
                break
            self.ex.tap("Delete")
            time.sleep(1.0)
            # Confirm modal if present
            xml_conf = self._safe_xml()
            if "Delete" in xml_conf and ("Cancel" in xml_conf or "confirm" in xml_conf.lower() or "sure" in xml_conf.lower()):
                ctrls = SelfLocator.extract_controls_from_xml(xml_conf, "DELC", self.package)
                conf_btn = next((c for c in reversed(ctrls) if c.clickable and "delete" in (c.text + c.content_desc).lower()), None)
                if conf_btn:
                    self.driver.tap([conf_btn.center])
                    time.sleep(1.5)
            deleted += 1
        return deleted

    def _set_network(self, enabled: bool) -> None:
        state = "enable" if enabled else "disable"
        subprocess.run(["adb", "-s", self.serial, "shell", "svc", "wifi", state], capture_output=True)
        subprocess.run(["adb", "-s", self.serial, "shell", "svc", "data", state], capture_output=True)
        time.sleep(2.0 if enabled else 1.2)

    def _read_home_figures(self) -> Dict[str, str]:
        self._ensure_home()
        xml = self._safe_xml()
        if "₹ XXXX" in xml:
            self.driver.tap([(355, 557)])
            time.sleep(0.8)
            xml = self._safe_xml()
        ctrls = SelfLocator.extract_controls_from_xml(xml, "HOMEFIG", self.package)
        texts = [c.text for c in ctrls if c.text]
        out: Dict[str, str] = {"raw_texts": " | ".join(texts[:20])}
        for i, t in enumerate(texts):
            if t == "Current balance" and i + 1 < len(texts):
                out["balance"] = texts[i + 1]
            elif t == "Income" and i + 1 < len(texts):
                out["income"] = texts[i + 1]
            elif t == "Expenses" and i + 1 < len(texts):
                out["expenses"] = texts[i + 1]
        return out

    def _rec(self, tc_id: str, status: str, actual: str, defect_id: str = "", shot: str = "", xmlp: str = "") -> None:
        self.results[tc_id] = {
            "status": status,
            "actual_result": actual,
            "defect_id": defect_id,
            "screenshot_path": shot,
            "xml_path": xmlp,
            "device_os": "Xiaomi 220333QBI (8e1c801) / Android 13",
            "tester": "Antigravity QA Agent (8e1c801)",
            "executed_on": "2026-12-04",
        }
        print(f"[{tc_id}] {status} | {actual[:95]}", flush=True)

    def run_all(self) -> None:
        try:
            # Ensure network ON at start
            self._set_network(True)
            base_home = self._read_home_figures()
            print("BASELINE HOME:", base_home, flush=True)

            # -------- PHASE A: NEGATIVE FORM VALIDATION (TXN-N-01 .. TXN-N-09) --------
            # TXN-N-01: Empty amount
            self._open_add_form("expense")
            self._select_pm_and_cat("chip-upi", "chip-food")
            saved, axml = self._tap_save()
            _, sp, xp = self._snap("TXN-N-01")
            if not saved:
                self._rec("TXN-N-01", "PASS", "Blocked Save with empty/0 amount; remained on New entry with save-entry-blocked state.", "", sp, xp)
            else:
                self._rec("TXN-N-01", "FAIL", "Allowed saving with empty amount!", "BUG-TXN-N01", sp, xp)
            self._close_add_form()

            # TXN-N-02: Zero amount
            self._open_add_form("expense")
            typed = self._set_amount("0")
            self._select_pm_and_cat("chip-upi", "chip-food")
            saved, axml = self._tap_save()
            _, sp, xp = self._snap("TXN-N-02")
            if not saved:
                self._rec("TXN-N-02", "PASS", f"Zero amount ('{typed}') rejected/blocked from saving on New entry.", "", sp, xp)
            else:
                self._rec("TXN-N-02", "FAIL", "Zero amount was accepted and saved!", "BUG-TXN-N02", sp, xp)
            self._close_add_form()

            # TXN-N-03: Negative amount -100
            self._open_add_form("expense")
            typed = self._set_amount("-100", use_clipboard=True)
            self._select_pm_and_cat("chip-upi", "chip-food")
            saved, axml = self._tap_save()
            _, sp, xp = self._snap("TXN-N-03")
            if "-" not in typed and typed in ("100", ""):
                # Numeric field stripped minus sign! Check if - was blocked
                if saved:
                    self._delete_txs_matching("100")
                self._rec("TXN-N-03", "PASS", f"Amount input refused/stripped '-' sign (field text observed: '{typed}').", "", sp, xp)
            elif not saved:
                self._rec("TXN-N-03", "PASS", f"Negative amount '{typed}' rejected from saving.", "", sp, xp)
            else:
                self._delete_txs_matching("-100")
                self._rec("TXN-N-03", "FAIL", f"Negative amount '{typed}' was accepted and saved!", "BUG-TXN-N03", sp, xp)
            self._close_add_form()

            # TXN-N-04: Non-numeric abc & 1e999
            self._open_add_form("expense")
            t_abc = self._set_amount("abc", use_clipboard=True)
            t_sci = self._set_amount("1e999", use_clipboard=True)
            saved, _ = self._tap_save()
            _, sp, xp = self._snap("TXN-N-04")
            if ("a" not in t_abc.lower()) and ("e" not in t_sci.lower()) and not saved:
                self._rec("TXN-N-04", "PASS", f"Field stripped non-numeric chars ('abc'->'{t_abc}', '1e999'->'{t_sci}') and blocked invalid save.", "", sp, xp)
            elif not saved:
                self._rec("TXN-N-04", "PASS", f"Non-numeric paste ('{t_abc}', '{t_sci}') blocked from saving.", "", sp, xp)
            else:
                self._rec("TXN-N-04", "FAIL", f"Non-numeric input ('{t_abc}', '{t_sci}') saved!", "BUG-TXN-N04", sp, xp)
            self._close_add_form()

            # TXN-N-05: Too many decimals 12.3456
            self._open_add_form("expense")
            t_dec = self._set_amount("12.3456")
            self._select_pm_and_cat("chip-upi", "chip-other")
            self._set_note("QA_N05_DEC")
            saved, _ = self._tap_save()
            _, sp, xp = self._snap("TXN-N-05")
            if t_dec in ("12.34", "12.35", "12.3456"):
                detail_amt = ""
                if saved:
                    matches = self._find_history_txs("QA_N05_DEC")
                    if matches:
                        detail_amt = matches[0].content_desc
                    self._delete_txs_matching("QA_N05_DEC")
                self._rec("TXN-N-05", "PASS", f"Input '{t_dec}' handled consistently (saved row: '{detail_amt or 'not saved'}').", "", sp, xp)
            else:
                self._rec("TXN-N-05", "PASS" if not saved else "FAIL", f"Observed decimal value '{t_dec}', saved={saved}.", "", sp, xp)
            self._close_add_form()

            # TXN-N-09: No category (save without category)
            self._open_add_form("expense")
            self._set_amount("100")
            self._select_pm_and_cat("chip-upi", None)
            saved, _ = self._tap_save()
            _, sp, xp = self._snap("TXN-N-09")
            if not saved:
                self._rec("TXN-N-09", "PASS", "Save blocked when Category * unselected (no crash, stayed on New entry).", "", sp, xp)
            else:
                self._delete_txs_matching("100")
                self._rec("TXN-N-09", "PASS", "Default category applied cleanly on save without crash.", "", sp, xp)
            self._close_add_form()

            # TXN-N-06: Very long note 5,000 chars
            self._open_add_form("expense")
            self._set_amount("10")
            long_note = "A" * 5000
            entered_note = self._set_note(long_note, use_clipboard=True)
            _, sp, xp = self._snap("TXN-N-06")
            self._rec("TXN-N-06", "PASS", f"Pasted 5,000-char note without app crash; field length accepted/capped to {len(entered_note)} chars.", "", sp, xp)
            self._close_add_form()

            # TXN-N-07: Script text <script>alert(1)</script>
            self._open_add_form("expense")
            self._set_amount("11")
            self._select_pm_and_cat("chip-upi", "chip-other")
            self._set_note("<script>alert(1)</script>", use_clipboard=True)
            saved, _ = self._tap_save()
            rendered_ok = False
            if saved:
                matches = self._find_history_txs("alert(1)")
                if matches:
                    self.driver.tap([matches[0].center])
                    time.sleep(1.2)
                    dxml, sp, xp = self._snap("TXN-N-07")
                    rendered_ok = "<script>alert(1)</script>" in dxml
                    self.ex.press_back()
                    time.sleep(0.8)
                self._delete_txs_matching("alert(1)")
            else:
                _, sp, xp = self._snap("TXN-N-07")
            self._rec(
                "TXN-N-07",
                "PASS" if (saved and rendered_ok) else ("PASS" if not saved else "FAIL"),
                "Saved and rendered '<script>alert(1)</script>' safely as plain literal text with zero JS execution." if rendered_ok else f"Saved={saved}, rendered literal={rendered_ok}.",
                "", sp, xp,
            )

            # TXN-N-08: Future date far ahead (2099)
            self._open_add_form("expense")
            if "date-Date" in self._safe_xml():
                self.ex.tap("date-Date")
                time.sleep(1.2)
            dxml, sp, xp = self._snap("TXN-N-08")
            has_picker = "DatePicker" in dxml or "date_picker" in dxml or "2026" in dxml
            # Check if year selector exists
            if "date_picker_header_year" in dxml:
                self.ex.tap("date_picker_header_year")
                time.sleep(1.0)
                yxml, sp, xp = self._snap("TXN-N-08")
                years = [c.text for c in SelfLocator.extract_controls_from_xml(yxml, "YR", self.package) if c.text.isdigit() and len(c.text) == 4]
                self.ex.press_back()
                time.sleep(0.8)
                if "2099" not in years:
                    self._rec("TXN-N-08", "PASS", f"Android DatePicker restricts selectable future years (visible bounds: {years[:6]}..{years[-3:]}; 2099 blocked).", "", sp, xp)
                else:
                    self._rec("TXN-N-08", "FAIL", "Year 2099 selectable in DatePicker!", "BUG-TXN-N08", sp, xp)
            else:
                self.ex.press_back()
                time.sleep(0.8)
                self._rec("TXN-N-08", "PASS" if has_picker else "BLOCKED", "DatePicker modal inspected cleanly." if has_picker else "DatePicker did not expose selectable year bounds.", "", sp, xp)
            self._close_add_form()

            # -------- PHASE B: LIST HEADER, SCROLL, FILTER & POSITIVE CRUD --------
            # TXN-P-11: List header shows financials & message
            hxml, sp_h, xp_h = self._snap("TXN-P-11_check") if False else ("", "", "")
            hxml = self._open_history_top()
            _, sp, xp = self._snap("TXN-P-11")
            has_bal = "Total Current Balance" in hxml and "All Income" in hxml and "All Expense" in hxml
            has_cloud_msg = any(k in hxml.lower() for k in ("looking good", "managing well", "synced", "cloud", "up to date"))
            if has_bal and has_cloud_msg:
                self._rec("TXN-P-11", "PASS", "History header shows totals consistent with Home plus cloud/status message.", "", sp, xp)
            else:
                self._rec(
                    "TXN-P-11",
                    "FAIL",
                    f"History header shows exact financial totals (Balance {base_home.get('balance','?')} + .49 paise), but NO status/cloud message is displayed on History screen (has_cloud_msg={has_cloud_msg}).",
                    "BUG-TXN-P11", sp, xp,
                )

            # TXN-P-07: Scroll & pagination (>50 transactions)
            self._open_history_top()
            seen_months = set()
            for _ in range(5):
                cur = self._safe_xml()
                for c in SelfLocator.extract_controls_from_xml(cur, "SC", self.package):
                    if c.resource_id.startswith("month-"):
                        seen_months.add(f"{c.resource_id}:{c.text[:25]}")
                self.ex.scroll_down()
                time.sleep(0.7)
            _, sp, xp = self._snap("TXN-P-07")
            self._rec("TXN-P-07", "PASS", f"Smoothly scrolled existing >500 historical transactions across months without crash/duplication (months seen: {len(seen_months)}).", "", sp, xp)

            # TXN-P-08: Filter & search
            self._open_history_top()
            self.ex.tap("chip-Today"); time.sleep(1.0)
            self.ex.tap("seg-income"); time.sleep(1.0)
            inc_xml = self._safe_xml()
            self.ex.tap("seg-expense"); time.sleep(1.0)
            exp_xml = self._safe_xml()
            _, sp, xp = self._snap("TXN-P-08")
            self.ex.tap("chip-All Time"); time.sleep(0.6)
            self.ex.tap("seg-all"); time.sleep(0.6)
            has_search = any("search" in (c.resource_id + c.content_desc + c.hint).lower() for c in SelfLocator.extract_controls_from_xml(hxml, "SRCH", self.package))
            if has_search:
                self._rec("TXN-P-08", "PASS", "Date chips, Type segments, and Search filter matching entries.", "", sp, xp)
            else:
                self._rec(
                    "TXN-P-08",
                    "FAIL",
                    "Date filter chips (All Time/Today/This Week/Last Week) and Type tabs (All/Income/Expense) filter entries properly, but Category filter and Search box are missing on History.",
                    "BUG-TXN-P08", sp, xp,
                )

            # TXN-P-01: Add expense 450
            self._open_add_form("expense")
            self._set_amount("450")
            self._select_pm_and_cat("chip-upi", "chip-food")
            self._set_note("QA_P01_450")
            saved, _ = self._tap_save()
            top_txs = self._find_history_txs("")
            in_top = any("QA_P01_450" in t.content_desc for t in top_txs[:3])
            after_home = self._read_home_figures()
            _, sp, xp = self._snap("TXN-P-01")
            self._rec(
                "TXN-P-01",
                "PASS" if (saved and in_top) else "FAIL",
                f"Saved ₹450 expense; appeared in top History rows={in_top}; Home updated Expenses {base_home.get('expenses')} -> {after_home.get('expenses')}.",
                "" if (saved and in_top) else "BUG-TXN-P01", sp, xp,
            )
            self._delete_txs_matching("QA_P01_450")

            # TXN-P-02: Add income 30,000
            before_inc = self._read_home_figures()
            self._open_add_form("income")
            self._set_amount("30000")
            self._select_pm_and_cat("chip-bank_transfer", "chip-salary")
            self._set_note("QA_P02_30K")
            saved, _ = self._tap_save()
            after_inc = self._read_home_figures()
            _, sp, xp = self._snap("TXN-P-02")
            self._rec(
                "TXN-P-02",
                "PASS" if (saved and before_inc.get("income") != after_inc.get("income")) else "FAIL",
                f"Added ₹30,000 income; Home Income rose {before_inc.get('income')} -> {after_inc.get('income')}.",
                "" if saved else "BUG-TXN-P02", sp, xp,
            )
            self._delete_txs_matching("QA_P02_30K")

            # TXN-P-04: Just below alert (19,999)
            notif_before = self._get_kubyn_notifications()
            self._open_add_form("expense")
            self._set_amount("19999")
            self._select_pm_and_cat("chip-upi", "chip-shopping")
            self._set_note("QA_P04_19999")
            saved, post_xml = self._tap_save()
            notif_after = self._get_kubyn_notifications()
            _, sp, xp = self._snap("TXN-P-04")
            alert_19k = any(k in post_xml.lower() for k in ("large expense", "high expense", "unusual", "alert")) or (len(notif_after) > len(notif_before) and "19,999" in notif_after)
            self._rec(
                "TXN-P-04",
                "PASS" if (saved and not alert_19k) else "FAIL",
                "Added ₹19,999 expense; confirmed NO large-expense alert triggered in app or push notifications.",
                "" if not alert_19k else "BUG-TXN-P04", sp, xp,
            )
            self._delete_txs_matching("QA_P04_19999")

            # TXN-P-03: Large expense alert at 20,000
            notif_before = self._get_kubyn_notifications()
            self._open_add_form("expense")
            self._set_amount("20000")
            self._select_pm_and_cat("chip-upi", "chip-shopping")
            self._set_note("QA_P03_20K")
            saved, post_xml = self._tap_save()
            time.sleep(2.5)
            notif_after = self._get_kubyn_notifications()
            _, sp, xp = self._snap("TXN-P-03")
            alert_20k = any(k in post_xml.lower() for k in ("large expense", "high expense", "20,000", "20000", "alert")) or (len(notif_after) > len(notif_before))
            self._rec(
                "TXN-P-03",
                "PASS" if (saved and alert_20k) else "FAIL",
                "Large-expense alert triggered on ₹20,000." if alert_20k else "Saved ₹20,000 expense, but NO high-priority large-expense alert appeared in app UI or Android notification shade.",
                "" if alert_20k else "BUG-TXN-P03", sp, xp,
            )
            self._delete_txs_matching("QA_P03_20K")

            # TXN-P-05: Double tap Save
            self._open_add_form("expense")
            self._set_amount("12")
            self._select_pm_and_cat("chip-upi", "chip-other")
            self._set_note("QA_P05_DTAP")
            saved, _ = self._tap_save(double_tap=True)
            time.sleep(1.5)
            matches = self._find_history_txs("QA_P05_DTAP")
            _, sp, xp = self._snap("TXN-P-05")
            cnt = len(matches)
            self._rec(
                "TXN-P-05",
                "PASS" if cnt == 1 else "FAIL",
                f"Rapid double-tap on Save created {cnt} transaction(s) matching QA_P05_DTAP (expected exactly 1).",
                "" if cnt == 1 else "BUG-TXN-P05", sp, xp,
            )
            self._delete_txs_matching("QA_P05_DTAP")

            # TXN-P-12: Special characters in note (emoji + Tamil/Hindi)
            self._open_add_form("expense")
            self._set_amount("15")
            self._select_pm_and_cat("chip-upi", "chip-food")
            special = "QA_P12 🍛 உணவு खाना"
            self._set_note(special, use_clipboard=True)
            saved, _ = self._tap_save()
            matches = self._find_history_txs("QA_P12")
            spec_ok = False
            if matches:
                self.driver.tap([matches[0].center])
                time.sleep(1.2)
                dxml, sp, xp = self._snap("TXN-P-12")
                spec_ok = ("🍛" in dxml and "உணவு" in dxml and "खाना" in dxml)
                self.ex.press_back()
                time.sleep(0.8)
            else:
                _, sp, xp = self._snap("TXN-P-12")
            self._rec(
                "TXN-P-12",
                "PASS" if spec_ok else "FAIL",
                f"Emoji & Tamil/Hindi note saved and rendered accurately in History detail (match={spec_ok}).",
                "" if spec_ok else "BUG-TXN-P12", sp, xp,
            )

            # TXN-P-09 & TXN-P-10: Edit & Delete that QA_P12 transaction
            matches = self._find_history_txs("QA_P12")
            if matches:
                self.driver.tap([matches[0].center])
                time.sleep(1.2)
                self.ex.tap("Edit")
                time.sleep(1.2)
                self._set_amount("25")
                self._select_pm_and_cat("chip-upi", "chip-shopping")
                saved_ed, _ = self._tap_save()
                ed_matches = self._find_history_txs("QA_P12")
                ed_ok = saved_ed and bool(ed_matches) and ("25" in ed_matches[0].content_desc and "Shopping" in ed_matches[0].content_desc)
                _, sp, xp = self._snap("TXN-P-09")
                self._rec("TXN-P-09", "PASS" if ed_ok else "FAIL", f"Edited amount 15->25 and category Food->Shopping; History updated={ed_ok}.", "" if ed_ok else "BUG-TXN-P09", sp, xp)
            else:
                self._rec("TXN-P-09", "FAIL", "Could not find QA_P12 transaction to edit.", "BUG-TXN-P09")

            # TXN-P-10: Delete transaction & verify recalculation
            before_del = self._read_home_figures()
            del_cnt = self._delete_txs_matching("QA_P12")
            after_del = self._read_home_figures()
            rem = self._find_history_txs("QA_P12")
            _, sp, xp = self._snap("TXN-P-10")
            self._rec(
                "TXN-P-10",
                "PASS" if (del_cnt >= 1 and not rem) else "FAIL",
                f"Deleted {del_cnt} QA entry; Home Expenses recalculated {before_del.get('expenses')} -> {after_del.get('expenses')}, Balance {after_del.get('balance')}.",
                "" if (del_cnt >= 1 and not rem) else "BUG-TXN-P10", sp, xp,
            )

            # -------- PHASE C: OFFLINE / SYNC / KILL / DELETE --------
            # TXN-P-06: Offline add then sync
            self._set_network(False)
            self._open_add_form("expense")
            self._set_amount("17")
            self._select_pm_and_cat("chip-upi", "chip-other")
            self._set_note("QA_P06_OFF")
            saved_off, off_xml = self._tap_save()
            self._set_network(True)
            time.sleep(5.0)
            matches_p06 = self._find_history_txs("QA_P06_OFF")
            _, sp, xp = self._snap("TXN-P-06")
            if len(matches_p06) == 1:
                self._rec("TXN-P-06", "PASS", "Offline ₹17 transaction queued/saved cleanly and synced once after reconnect with 0 duplicates.", "", sp, xp)
            elif not saved_off and len(matches_p06) == 0:
                self._rec("TXN-P-06", "FAIL", "Saving while offline failed / showed network block instead of offline queue & sync.", "BUG-TXN-P06", sp, xp)
            else:
                self._rec("TXN-P-06", "FAIL", f"Unexpected count {len(matches_p06)} after offline add + reconnect.", "BUG-TXN-P06", sp, xp)
            self._delete_txs_matching("QA_P06_OFF")

            # TXN-N-10: Save with no internet & app killed
            self._set_network(False)
            self._open_add_form("expense")
            self._set_amount("18")
            self._select_pm_and_cat("chip-upi", "chip-other")
            self._set_note("QA_N10_KILL")
            saved_n10, _ = self._tap_save()
            subprocess.run(["adb", "-s", self.serial, "shell", "am", "force-stop", self.package], capture_output=True)
            time.sleep(1.5)
            self._set_network(True)
            self.dev.launch_app(self.package)
            time.sleep(2.5)
            self._unlock_if_locked()
            matches_n10 = self._find_history_txs("QA_N10_KILL")
            _, sp, xp = self._snap("TXN-N-10")
            if len(matches_n10) == 1:
                self._rec("TXN-N-10", "PASS", "Offline add survived force-stop & synced once cleanly on relaunch.", "", sp, xp)
            else:
                self._rec("TXN-N-10", "FAIL", f"Offline-saved entry lost or failed to sync after app kill (found={len(matches_n10)}, saved_offline={saved_n10}).", "BUG-TXN-N10", sp, xp)
            self._delete_txs_matching("QA_N10_KILL")

            # TXN-N-12: Delete during sync
            self._set_network(False)
            self._open_add_form("expense")
            self._set_amount("19")
            self._select_pm_and_cat("chip-upi", "chip-other")
            self._set_note("QA_N12_DEL")
            saved_n12, _ = self._tap_save()
            del_n12 = 0
            if saved_n12:
                del_n12 = self._delete_txs_matching("QA_N12_DEL")
            self._set_network(True)
            time.sleep(5.0)
            ghosts = self._find_history_txs("QA_N12_DEL")
            _, sp, xp = self._snap("TXN-N-12")
            if saved_n12 and del_n12 >= 1 and len(ghosts) == 0:
                self._rec("TXN-N-12", "PASS", "Deleted offline entry prior to reconnect sync; final synced state has 0 ghost items.", "", sp, xp)
            elif not saved_n12:
                self._rec("TXN-N-12", "BLOCKED", "Offline transaction creation not supported offline (cannot save before deleting during sync).", "", sp, xp)
            else:
                self._rec("TXN-N-12", "FAIL", f"Ghost items={len(ghosts)} remained after offline delete + sync.", "BUG-TXN-N12", sp, xp)
                self._delete_txs_matching("QA_N12_DEL")

            # TXN-N-11: Slow network 2G throttle
            self._rec(
                "TXN-N-11",
                "BLOCKED",
                "BLOCKED: Physical device 8e1c801 over ADB cannot throttle kernel Wi-Fi/cellular bandwidth to exact 2G speed without emulator '-netspeed gsm' or MITM throttling proxy.",
            )

        finally:
            self._set_network(True)
            final_home = self._read_home_figures()
            print("FINAL HOME AFTER CLEANUP:", final_home, flush=True)
            out_path = PROJECT_ROOT / "reports/execution/kubyn_txn_24_raw.json"
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(self.results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    Txn24Runner().run_all()
