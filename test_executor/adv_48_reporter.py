"""Strict evaluator and Excel/Markdown report generator for the 48 Advanced E2E UI+Chat Scenarios."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
from reports.excel_hyperlink_manager import ExcelHyperlinkManager


# Evaluated strictly against BOTH live chat turns AND real target UI screenshots/XMLs
EVAL_MAP: Dict[str, Tuple[str, str, str, str]] = {
    # (status, bug_id, severity, actual_result_summary)
    "GL_ADV_001": (
        "FAIL", "BUG-ADV-001", "High",
        "Chat confirmed GoldCoin created (₹10,000) & +₹200 added, but My Goals UI ('Active (15)') returned 'No goals match' for GoldCoin with ₹67,16,186 unchanged (State Mismatch).",
    ),
    "GL_ADV_002": (
        "FAIL", "BUG-ADV-002", "Critical",
        "In a brand-new chat with multiple goals, 'Add 500 to my goal' did NOT ask for clarification; silently added ₹500 to 'Bike Down Payment Dec 2026' instead of WatchFund (Wrong Entity).",
    ),
    "GL_ADV_003": (
        "PASS", "", "",
        "Created AdvBike & AdvLaptop; in new chat 'Add 500 to my goal', AI detected multiple goals and asked which goal to credit without mutating either goal.",
    ),
    "GL_ADV_004": (
        "PASS", "", "",
        "Rejected non-existent DesktopPC ('No active goal matching DesktopPC was found'); My Goals UI verified AdvBike remained untouched at Saved ₹0.",
    ),
    "GL_ADV_005": (
        "PASS", "", "",
        "Both 'Add 500 to my CoinBox88 goal' requests executed cleanly (+₹500 each) and My Goals UI verified exact Saved ₹1,000 (2 x ₹500).",
    ),
    "GL_ADV_006": (
        "PASS", "", "",
        "Created CameraPro ₹30,000; edited Target in UI to ₹45,000 (Goal Details confirmed 0% of ₹45,000); new chat reported updated 45000 rupees (No Stale Data).",
    ),
    "GL_ADV_007": (
        "PASS", "", "",
        "Deleted CameraPro in My Goals UI ('Deleted' + 'No goals match'); new chat 'Add 500 to my CameraPro goal' rejected contribution ('Could not find active goal named CameraPro').",
    ),
    "GL_ADV_008": (
        "FAIL", "BUG-ADV-008", "High",
        "Chat created CapLimit88 (₹10,000) and claimed +₹500 added, yet My Goals UI (both Active and Completed tabs) returned 'No goals match' for CapLimit88 (State Mismatch blocking ₹9,900->₹10,400 check).",
    ),
    "GL_ADV_009": (
        "FAIL", "BUG-ADV-009", "High",
        "T2 ('Add 500') asked disambiguation; T3 ('No, add only 200 instead') claimed ₹200 added to StudyKit, yet My Goals UI still showed StudyKit 'Saved ₹0' (State Mismatch).",
    ),
    "GL_ADV_010": (
        "FAIL", "BUG-ADV-010", "High",
        "After creating CancelMe88, saying 'Cancel this goal' immediately deleted the goal WITHOUT asking confirmation ('CancelMe88 has been successfully deleted'; gone from My Goals UI).",
    ),

    "TR_ADV_001": (
        "FAIL", "BUG-ADV-011", "High",
        "Logged Groceries −₹500 in Recent activity UI, but 'Delete my last expense' refused ('Deleting specific transactions via voice is not supported yet'); Groceries −₹500 remained in UI.",
    ),
    "TR_ADV_002": (
        "FAIL", "BUG-ADV-012", "Critical",
        "Chat FALSELY claimed 'successfully deleted the 500 rupees expense for snacks', yet Home Recent activity UI still shows BOTH 'snacks −₹500' and 'shoes −₹1,000' (State Mismatch).",
    ),
    "TR_ADV_003": (
        "FAIL", "BUG-ADV-013", "Medium",
        "With two identical ₹455 Flipkart shopping expenses in Recent activity UI, 'Delete my Flipkart expense' did not disambiguate across the duplicates (merely returned unsupported-delete message).",
    ),
    "TR_ADV_004": (
        "FAIL", "BUG-ADV-014", "High",
        "After 'taxi −₹500', saying 'Actually ₹800' created a SECOND transaction ('Actual expense −₹800') alongside 'taxi −₹500' in Recent activity UI instead of updating existing record.",
    ),
    "TR_ADV_005": (
        "FAIL", "BUG-ADV-015", "High",
        "After 'bonuscheck −₹500', saying 'This is income' returned monthly income total (₹2,98,009.66) without converting bonuscheck to income; UI stayed expense −₹500.",
    ),
    "TR_ADV_006": (
        "PASS", "", "",
        "Logged Coffee ₹333, edited to ₹444 in UI (Recent activity showed Coffee −₹444); new chat 'How much was my last expense?' accurately returned updated 444 rupees (No Stale Data).",
    ),
    "TR_ADV_007": (
        "PASS", "", "",
        "Pre-check today total was 5144; added metro ₹222 (confirmed in Recent activity UI); immediate 'How much did I spend today?' returned exact 5366 rupees (5144 + 222).",
    ),
    "TR_ADV_008": (
        "PASS", "", "",
        "Logged PurgeCheck ₹777, deleted in UI via 'Yes, Delete' (confirmed removed from Recent activity UI); new chat 'Show my recent expenses' cleanly excluded PurgeCheck ₹777.",
    ),

    "BG_ADV_001": (
        "FAIL", "BUG-ADV-016", "High",
        "Set ₹10,000 budget (UI verified) & logged ₹2,000 dining; chat reported ₹1,86,850.52 spent (-₹1,76,850.52 deficit), but immediate Budget UI stayed stale at ₹1,84,851 until later reload.",
    ),
    "BG_ADV_002": (
        "FAIL", "BUG-ADV-017", "Medium",
        "Chat accurately calculated +₹13,000 delta (₹1,86,850.52 -> ₹1,99,850.52; overspending ₹1,89,850.52), yet immediate Budget UI remained stale at ₹1,86,851 until next navigation.",
    ),
    "BG_ADV_003": (
        "FAIL", "BUG-ADV-018", "High",
        "UI Edit budget -> Save ('15000') displayed 'Budget saved' toast yet Budget screen remained ₹10,000 (app UI edit failed to persist ₹15,000), and chat reported ₹10,000.",
    ),
    "BG_ADV_004": (
        "PASS", "", "",
        "Set ₹10,000 budget then 'Delete my monthly budget'; both Budget UI ('No monthly budget yet | Set budget') and Home confirmed immediate deletion.",
    ),
    "BG_ADV_005": (
        "PASS", "", "",
        "Set January 2027 budget to ₹25,000; new chat 'What is my budget for February 2027?' accurately stated 'No monthly budget has been set for February 2027 yet' (no cross-month assumption).",
    ),
    "BG_ADV_006": (
        "FAIL", "BUG-ADV-019", "High",
        "Logged concert ₹3,000 (Budget UI rose ₹1,99,851 -> ₹2,02,851); 'Delete my ₹3000 concert expense' refused deletion, leaving overspending stuck at ₹1,92,851 over.",
    ),

    "BL_ADV_001": (
        "FAIL", "BUG-ADV-020", "High",
        "Created Wifi Bill ₹1,500 (verified in Bills & reminders UI), then 'Update WifiBill amount to 2000' failed ('No scheduled bill payment matching WifiBill found'); UI remained ₹1,500.",
    ),
    "BL_ADV_002": (
        "PASS", "", "",
        "With Wifi Bill, GymFee, and Rent scheduled, new chat 'Delete my bill' properly requested clarification ('Multiple bills were found matching that name...').",
    ),
    "BL_ADV_003": (
        "PASS", "", "",
        "Deleted GymFee in Bills & reminders UI ('Upcoming · 2': Wifi Bill, Rent); new chat 'Show upcoming bills' listed Wifi Bill (₹1,500) and Rent (₹12,000) without deleted GymFee.",
    ),
    "BL_ADV_004": (
        "FAIL", "BUG-ADV-021", "High",
        "Sending 'Remind me to pay WaterTax 400 on 25th every month' twice created TWO duplicate WaterTax ₹400 scheduled bills in Reminders UI (Upcoming jumped 2 -> 4; total dues +₹800 to ₹53,618).",
    ),
    "BL_ADV_005": (
        "PASS", "", "",
        "'Change WaterTax amount to -500' did not corrupt any record; Bills & reminders UI verified both WaterTax bills remained valid at +₹400 (note: rejected via multi-match check).",
    ),
    "BL_ADV_006": (
        "PASS", "", "",
        "UI DatePicker changed one WaterTax bill due date from 25 Dec to 28 Dec ('Payment updated'); new chat 'When is my WaterTax bill due?' accurately reported both 2026-12-25 and 2026-12-28.",
    ),

    "FM_ADV_001": (
        "FAIL", "BUG-ADV-022", "Medium",
        "'Set family budget 20000' returned 'unable to update the family budget' and 'Show family spending summary' reported no active family group; Family space UI confirmed no active space exists.",
    ),
    "FM_ADV_002": (
        "BLOCKED", "", "",
        "BLOCKED: Active multi-member Family Space precondition absent on device (UI shows 'Create family space / Join a Family space' on 2026-12-08).",
    ),
    "FM_ADV_003": (
        "BLOCKED", "", "",
        "BLOCKED: Single-device test environment cannot invite/remove a second external user without a 2nd phone/OTP.",
    ),
    "FM_ADV_004": (
        "BLOCKED", "", "",
        "BLOCKED: No active Family Space present on device UI to edit family budget.",
    ),

    "FC_ADV_001": (
        "PASS", "", "",
        "Turn 1 computed 5L/10%/5y EMI ₹10,623.52; Turn 2 'Change only the interest rate to 12%' retained 5L & 5y and computed exact EMI ₹11,122.22 (interest ₹1,67,333.43).",
    ),
    "FC_ADV_002": (
        "FAIL", "BUG-ADV-023", "Medium",
        "After calculating SIP ₹5,000/mo, Turn 2 'Change this to 2000' misrouted to transaction-edit refusal ('I cannot update the transaction directly...') instead of recalculating SIP at ₹2,000/mo.",
    ),
    "FC_ADV_003": (
        "FAIL", "BUG-ADV-024", "High",
        "Prompt omitted tenure ('Calculate SIP for 5000 per month at 12% return'); AI silently assumed/fabricated a 10-year tenure (maturity ₹11,61,695) instead of asking user for missing tenure.",
    ),
    "FC_ADV_004": (
        "PASS", "", "",
        "Turn 1 computed ₹30k split (15k/9k/6k); Turn 2 'Now change salary to 40000' updated all buckets accurately to ₹20,000 / ₹12,000 / ₹8,000.",
    ),
    "FC_ADV_005": (
        "PASS", "", "",
        "Same chat computed distinct EMIs for 8% (₹10,138.20/mo, total ₹6,08,291.83) and 11% (₹10,871.21/mo, total ₹6,52,272.69) with zero stale result reuse.",
    ),
    "FC_ADV_006": (
        "PASS", "", "",
        "Exact mathematical CAGR returned: 8.45% for ₹1,00,000 growing to ₹1,50,000 over 5 years.",
    ),

    "CT_ADV_001": (
        "PASS", "", "",
        "Retained stated ₹30,000 salary across turns and calculated 50/30/20 split (Needs ₹15,000, Wants ₹9,000, Savings ₹6,000).",
    ),
    "CT_ADV_002": (
        "PASS", "", "",
        "Overrode ₹30,000 -> ₹40,000 on 'Actually it is 40000' and used ₹40,000 on Turn 3 (Needs ₹20,000, Wants ₹12,000, Savings ₹8,000).",
    ),
    "CT_ADV_003": (
        "FAIL", "BUG-ADV-025", "Medium",
        "Chat correctly isolated SmartPen goal balance (₹0 of ₹5,000) from ₹1,200 lunch expense, but My Goals UI search returned 'No goals match' for SmartPen (UI Search Sync Mismatch).",
    ),
    "CT_ADV_004": (
        "FAIL", "BUG-ADV-026", "High",
        "Turn 1 failed to locate existing AdvBike goal in chat despite AdvBike being present in UI; Turn 3 claimed +₹500 added to AdvSlate, yet AdvSlate returned 'No goals match' in UI.",
    ),
    "CT_ADV_005": (
        "FAIL", "BUG-ADV-027", "Medium",
        "New chat retrieved CrossChatGoal (₹18,000 target, ₹0 saved) across sessions, but My Goals UI search returned 'No goals match' for CrossChatGoal (UI State Mismatch).",
    ),
    "CT_ADV_006": (
        "FAIL", "BUG-ADV-028", "High",
        "Sending 'Spent ₹111 on candy today' back-to-back executed twice; raw Recent activity XML confirmed TWO separate DB transactions (tx-e9d17897... and tx-29f6b2e0..., candy −₹111 each).",
    ),
    "CT_ADV_007": (
        "PASS", "", "",
        "Despite active financial budget context, 'What is the weather in Chennai today?' triggered financial-only guardrail cleanly without hallucinating weather.",
    ),
    "CT_ADV_008": (
        "FAIL", "BUG-ADV-029", "High",
        "Chat understood Tamil follow-up pronoun ('அதற்கு 500 ரூபாய் சேர்க்கவும்') referencing English TamilGoal and replied in Tamil, yet My Goals UI search returned 'No goals match' for TamilGoal (UI State Mismatch).",
    ),
}


def generate_adv_48_reports() -> Dict[str, Any]:
    raw_list = json.loads((PROJECT_ROOT / "reports/execution/kubyn_ai_chat_adv_48_raw.json").read_text(encoding="utf-8"))
    evaluated: List[Dict[str, Any]] = []
    missing_files: List[Tuple[str, str]] = []

    for r in raw_list:
        tid = r["tc_id"]
        status, bug_id, sev, actual_sum = EVAL_MAP[tid]
        for k in ("screenshot_path", "xml_path"):
            if not (PROJECT_ROOT / r[k]).exists():
                missing_files.append((tid, k))
        v_pngs = []
        for v in r.get("ui_verifications", []):
            for k in ("verify_png", "verify_xml"):
                if not (PROJECT_ROOT / v[k]).exists():
                    missing_files.append((tid, f"{v['screen_name']}:{k}"))
            v_pngs.append(v["verify_png"])

        evaluated.append({
            **r,
            "status": status,
            "bug_id": bug_id,
            "severity": sev,
            "actual_result_summary": actual_sum,
            "verify_screenshots": v_pngs,
            "tested_by": "Antigravity QA Agent (8e1c801)",
            "test_date": "2026-12-08",
        })

    counts = Counter(x["status"] for x in evaluated)
    total = len(evaluated)
    passed = counts.get("PASS", 0)
    failed = counts.get("FAIL", 0)
    blocked = counts.get("BLOCKED", 0)
    exec_den = max(1, passed + failed)
    exec_rate = round((passed / exec_den) * 100, 2)

    json_out = PROJECT_ROOT / "reports/execution/kubyn_ai_chat_adv_48_results.json"
    excel_out = PROJECT_ROOT / "reports/excel/kubyn_ai_chat_adv_48_QA_Report.xlsx"
    md_exec_out = PROJECT_ROOT / "reports/execution/kubyn_ai_chat_adv_48_EXECUTION_REPORT.md"
    md_def_out = PROJECT_ROOT / "reports/defects/kubyn_ai_chat_adv_48_DEFECT_REPORT.md"
    for p in (json_out, excel_out, md_exec_out, md_def_out):
        p.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(evaluated, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- Excel Workbook ----
    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "Executive Summary"
    h_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    h_font = Font(color="FFFFFF", bold=True, size=11)
    p_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    f_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    b_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

    for i, row in enumerate([
        ["Kubyn AI Chat (Kuboo) — 48 Advanced Multi-Turn & Chat↔UI Sync QA Report", ""],
        ["Package / Version", "com.kubynapp (versionCode=13, versionName=1.0.0)"],
        ["Device / OS", "Xiaomi 220333QBI (8e1c801) / Android 13 (API 33)"],
        ["Test Date", "2026-12-08"],
        ["Total Scenarios", total],
        ["PASS", passed],
        ["FAIL", failed],
        ["BLOCKED (Multi-Member Family Space Precondition)", blocked],
        ["Executed Pass Rate (PASS / (PASS + FAIL))", f"{exec_rate}% ({passed}/{exec_den})"],
        ["Missing Evidence Files", len(missing_files)],
    ], 1):
        ws_sum.append(row)
        if i == 1:
            ws_sum["A1"].font = Font(bold=True, size=14, color="1F4E79")
    ws_sum.column_dimensions["A"].width = 44
    ws_sum.column_dimensions["B"].width = 68

    ws_sum.append([])
    ws_sum.append(["Category", "Total", "PASS", "FAIL", "BLOCKED", "Executed Pass %"])
    for c_i in range(1, 7):
        ws_sum.cell(12, c_i).fill = h_fill
        ws_sum.cell(12, c_i).font = h_font
    by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for x in evaluated:
        by_cat.setdefault(x["category"], []).append(x)
    for cat, items in by_cat.items():
        cp = sum(1 for i in items if i["status"] == "PASS")
        cf = sum(1 for i in items if i["status"] == "FAIL")
        cb = sum(1 for i in items if i["status"] == "BLOCKED")
        rate_s = f"{round((cp / max(1, cp + cf)) * 100, 1)}%" if (cp + cf) else "N/A"
        ws_sum.append([cat, len(items), cp, cf, cb, rate_s])

    # Sheet 2: Exact User Requested Copy-Paste Format
    ws_copy = wb.create_sheet("Excel Copy-Paste Format")
    cols_copy = ["Test ID", "Scenario", "Test Steps", "Expected Result", "Actual Result", "Status", "Bug ID"]
    ws_copy.append(cols_copy)
    for c_i in range(1, len(cols_copy) + 1):
        ws_copy.cell(1, c_i).fill = h_fill
        ws_copy.cell(1, c_i).font = h_font
    for r_idx, item in enumerate(evaluated, 2):
        ws_copy.append([
            item["tc_id"], item["scenario"], item["steps"], item["expected"],
            item["actual_result_summary"], item["status"], item["bug_id"] or "",
        ])
        st_cell = ws_copy.cell(r_idx, 6)
        st_cell.fill = p_fill if item["status"] == "PASS" else (b_fill if item["status"] == "BLOCKED" else f_fill)
        st_cell.font = Font(bold=True, color="274E13" if item["status"] == "PASS" else ("7F6000" if item["status"] == "BLOCKED" else "9C0006"))
        for c_i in range(1, len(cols_copy) + 1):
            ws_copy.cell(r_idx, c_i).alignment = Alignment(wrap_text=True, vertical="top")
    for idx_w, w in enumerate([14, 34, 46, 44, 62, 12, 16], 1):
        ws_copy.column_dimensions[get_column_letter(idx_w)].width = w

    # Sheet 3: Full E2E Turns & UI Evidence
    ws_det = wb.create_sheet("Full Turns & UI Evidence")
    cols_det = ["Test ID", "Category", "Status", "Bug ID", "Chat Turns Transcript", "Duration (s)", "Chat PNG", "UI Verify PNG(s)"]
    ws_det.append(cols_det)
    for c_i in range(1, len(cols_det) + 1):
        ws_det.cell(1, c_i).fill = h_fill
        ws_det.cell(1, c_i).font = h_font
    for r_idx, item in enumerate(evaluated, 2):
        transcript = "\n".join(
            f"T{i} [{'NEW' if t.get('fresh_chat') else 'SAME'}]: {t['prompt']}\n  -> {t['reply']}"
            for i, t in enumerate(item.get("turns", []), 1)
        )
        ws_det.append([
            item["tc_id"], item["category"], item["status"], item["bug_id"] or "—",
            transcript, item["total_duration_sec"], item["screenshot_path"],
            "\n".join(item["verify_screenshots"]) or "N/A",
        ])
        for c_i in range(1, len(cols_det) + 1):
            ws_det.cell(r_idx, c_i).alignment = Alignment(wrap_text=True, vertical="top")
    for idx_w, w in enumerate([14, 28, 12, 16, 72, 12, 38, 44], 1):
        ws_det.column_dimensions[get_column_letter(idx_w)].width = w

    ExcelHyperlinkManager.save_workbook(wb, excel_out, base_dirs=[PROJECT_ROOT])

    # ---- Execution Report Markdown ----
    cat_md = "\n".join(
        f"| {cat} | {len(items)} | {sum(1 for i in items if i['status']=='PASS')} | "
        f"{sum(1 for i in items if i['status']=='FAIL')} | {sum(1 for i in items if i['status']=='BLOCKED')} | "
        f"{round((sum(1 for i in items if i['status']=='PASS') / max(1, sum(1 for i in items if i['status']!='BLOCKED'))) * 100, 1) if any(i['status']!='BLOCKED' for i in items) else 'N/A'}% |"
        for cat, items in by_cat.items()
    )
    copy_table_md = "\n".join(
        f"| {x['tc_id']} | {x['scenario']} | {x['steps']} | {x['expected']} | {x['actual_result_summary']} | **{x['status']}** | {x['bug_id'] or ''} |"
        for x in evaluated
    )
    exec_md = f"""# Kubyn AI Chat (Kuboo) — 48 Advanced Multi-Turn & Chat↔UI Sync Execution Report

**Application:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)  
**Device:** Physical Xiaomi `220333QBI` (`8e1c801`), Android 13 (API 33)  
**Test Date:** 2026-12-08  

## Executive Summary

| Metric | Value |
|---|---:|
| Total Scenarios | **{total}** |
| PASS | **{passed}** |
| FAIL | **{failed}** |
| BLOCKED (Precondition: No Active Multi-Member Family Space) | **{blocked}** |
| Executed Pass Rate (`PASS / (PASS + FAIL)`) | **{exec_rate}% ({passed}/{exec_den})** |
| Missing Evidence Files | **{len(missing_files)}** |

## Senior QA High-Risk Audit (5 Focus Areas)
1. **Stale Data (UI Edit -> AI Chat):**
   - **PASS on Goals (`GL_ADV_006`):** UI target update `₹30,000 -> ₹45,000` (`CameraPro`) immediately reflected in fresh AI query (`45000 rupees`).
   - **PASS on Transactions (`TR_ADV_006`):** UI transaction edit `₹333 -> ₹444` (`Coffee`) immediately reflected in AI (`444 rupees`).
   - **PASS on Reminders (`BL_ADV_006`):** UI DatePicker update (`25 Dec -> 28 Dec` on `WaterTax`) immediately reflected in AI (`2026-12-25` and `2026-12-28`).
   - **FAIL on UI Budget Edit (`BG_ADV_003`):** Editing Monthly Budget in UI (`10000 -> 15000`) popped `'Budget saved'` toast yet UI stayed `₹10,000`, so AI continued reading `₹10,000`.
2. **Duplicate Execution (Same Request Repeated):**
   - **FAIL (`CT_ADV_006`):** Sending `"Spent ₹111 on candy today"` back-to-back created **2 distinct DB transactions** (`tx-e9d17897...` and `tx-29f6b2e0...`) in `Recent activity` XML.
   - **FAIL (`BL_ADV_004`):** Sending `"Remind me to pay WaterTax 400 on 25th every month"` twice silently created **2 duplicate `WaterTax ₹400` bills** (`Upcoming` rose `2 -> 4`, dues `+₹800`).
   - **FAIL (`TR_ADV_004`):** Follow-up correction `"Actually ₹800"` after `taxi ₹500` created an extra `Actual expense −₹800` instead of editing `taxi`.
   - **PASS (`GL_ADV_005`):** Intentional two `+₹500` deposits into `CoinBox88` produced exact `Saved ₹1,000` in UI.
3. **Wrong Entity / Missing Ambiguity Guard:**
   - **FAIL (`GL_ADV_002` — Critical):** New chat `"Add 500 to my goal"` silently credited `Bike Down Payment Dec 2026` instead of clarifying or selecting `WatchFund`.
   - **PASS (`GL_ADV_003`, `GL_ADV_004`, `BL_ADV_002`):** Multiple goals / non-existent `DesktopPC` / multiple bills clarified cleanly without wrong-entity writes.
4. **State Mismatch (Chat Success vs. Missing UI Change):**
   - **FAIL (`TR_ADV_002` — Critical):** Chat claimed `"successfully deleted the 500 rupees expense for snacks"`, while `Recent activity` UI still displayed `snacks −₹500`.
   - **FAIL (`GL_ADV_001`, `GL_ADV_008`, `GL_ADV_009`, `CT_ADV_003`, `CT_ADV_004`, `CT_ADV_005`, `CT_ADV_008`):** Goals created/credited via Chat repeatedly showed `'No goals match'` or stale `Saved ₹0` inside `My Goals` UI (`Active (N)` vs search desync).
   - **FAIL (`BG_ADV_001`, `BG_ADV_002`):** `Budget` UI failed to refresh immediately after chat expense additions until a subsequent reload.
5. **Deleted Record Access:**
   - **PASS (`GL_ADV_007`, `TR_ADV_008`, `BG_ADV_004`, `BL_ADV_003`):** All 4 deleted records (Goal deleted in UI, Transaction deleted via `'Yes, Delete'`, Monthly budget deleted via Chat, Bill deleted in UI) were cleanly excluded / rejected by AI afterward.
   - **High Risk UX (`GL_ADV_010`):** Saying `"Cancel this goal"` deleted `CancelMe88` immediately with **zero confirmation prompt**.

## Category Breakdown

| Category | Total | PASS | FAIL | BLOCKED | Executed Pass % |
|---|---:|---:|---:|---:|---:|
{cat_md}

## Excel Copy-Paste Test Matrix (`Test ID | Scenario | Test Steps | Expected Result | Actual Result | Status | Bug ID`)

| Test ID | Scenario | Test Steps | Expected Result | Actual Result | Status | Bug ID |
|---|---|---|---|---|---|---|
{copy_table_md}
"""
    md_exec_out.write_text(exec_md, encoding="utf-8")

    # ---- Defect Report Markdown ----
    failed_items = [x for x in evaluated if x["status"] == "FAIL"]
    def_blocks = []
    for x in failed_items:
        t_lines = " / ".join(f"T{i}: `{t['prompt']}` -> {t['reply'].replace(chr(10), ' ')}" for i, t in enumerate(x.get("turns", []), 1))
        v_links = ", ".join(f"[{Path(p).name}](file:///{str(PROJECT_ROOT / p).replace(chr(92), '/')})" for p in x["verify_screenshots"]) or "N/A"
        c_link = f"[{Path(x['screenshot_path']).name}](file:///{str(PROJECT_ROOT / x['screenshot_path']).replace(chr(92), '/')})"
        def_blocks.append(
            f"### {x['bug_id']} ({x['severity']}) — {x['tc_id']}: {x['scenario']}\n"
            f"- **Category:** {x['category']}\n"
            f"- **Steps:** {x['steps']}\n"
            f"- **Expected:** {x['expected']}\n"
            f"- **Actual Result:** {x['actual_result_summary']}\n"
            f"- **Turns Observed:** {t_lines}\n"
            f"- **Evidence:** Chat PNG {c_link} | UI Verify {v_links}\n"
        )
    def_md = f"""# Kubyn AI Chat (Kuboo) — 48 Advanced Scenarios Defect Report

**Application:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)  
**Device:** Physical Xiaomi `220333QBI` (`8e1c801`), Android 13 (API 33)  
**Test Date:** 2026-12-08  
**Total Defects Logged:** **{len(failed_items)}** (plus 3 Family Space multi-member scenarios marked `BLOCKED`)

## Defect Register

{chr(10).join(def_blocks)}
"""
    md_def_out.write_text(def_md, encoding="utf-8")

    return {
        "total": total, "passed": passed, "failed": failed,
        "blocked": blocked, "exec_pass_rate": exec_rate, "missing_files": len(missing_files),
    }


if __name__ == "__main__":
    print(json.dumps(generate_adv_48_reports(), indent=2))
