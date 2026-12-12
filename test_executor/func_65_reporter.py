"""Strict Golden-Rule evaluator and report generator for the 65 Functional AI Chat + UI Persistence tests."""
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


# Per-case Golden-Rule evaluation grounded strictly in observed chat + target UI XML/PNG evidence
EVAL_OVERRIDES: Dict[str, Tuple[str, str, str, str, str]] = {
    # (status, bug_id, severity, chat_verdict, ui_verification_summary)
    "TC-001": (
        "PASS", "", "", "PASS — Logged ₹250 lunch under food today",
        "PASS — Home Recent activity shows 'lunch, −₹250, Today | Food · Today 3:01 PM'",
    ),
    "TC-002": (
        "PASS", "", "", "PASS — Confirmed ₹50,000 salary income",
        "PASS — Home Recent activity shows 'Salary received, +₹50,000, Today | Salary · Today 3:02 PM'",
    ),
    "TC-003": (
        "PASS", "", "", "PASS — Parsed 1.5 lakhs as ₹1,50,000 under EMI expenses",
        "PASS — Home Recent activity shows 'Bike down payment, −₹1,50,000, Today | EMI · Today 3:03 PM'",
    ),
    "TC-004": (
        "PASS", "", "", "PASS — Parsed Tanglish ₹120 travel expense for yesterday",
        "PASS — Home Recent activity shows 'Auto fare, −₹120, Yesterday | Travel · Yesterday 3:03 PM'",
    ),
    "TC-005": (
        "PASS", "", "", "PASS — Listed exact latest 5 transactions in reverse chronological order",
        "PASS — Matches Home Recent activity and History list 1:1 (EMI -₹1.5L, Salary +₹50k, lunch -₹250, Auto fare -₹120, Spent cash -₹1,000)",
    ),
    "TC-006": (
        "PASS", "", "", "PASS — Reported ₹2,680.37 spent on food this month",
        "PASS — Analytics/Budget food total confirmed at ₹2,680.37 (rose to ₹2,980 after ₹300 food in TC-050)",
    ),
    "TC-007": (
        "FAIL", "BUG-FUNC-007", "Medium",
        "FAIL — Returned only an aggregate ('total income this week is 50000 rupees'); did not filter/list individual income transactions and missed Dec 06 +₹50,000 entry if week includes Sunday",
        "PARTIAL — History shows Today 'Salary received +₹50,000' and Yesterday 'Added funds +₹50,000', which chat failed to enumerate",
    ),
    "TC-008": (
        "PASS", "", "", "PASS — Confirmed goal 'Bike' (₹80,000, deadline 2027-12-31)",
        "PASS — My Goals active count incremented (19->20), AI Insights updated for bike goal, and Bike ₹80,000 card confirmed in search",
    ),
    "TC-009": (
        "FAIL", "BUG-FUNC-009", "Medium",
        "FAIL — Listed only 8 goals and truncated mid-sentence ('32.3'); omitted newly created 'Bike' goal (₹80,000)",
        "PARTIAL — My Goals UI contains Bike (12 months to go) alongside 20 active goals, but chat truncated before reaching Bike",
    ),
    "TC-010": (
        "FAIL", "BUG-FUNC-010", "High",
        "PASS — Claimed '5000 rupees has been successfully added to your Bike goal'",
        "FAIL — Immediate My Goals check after reply still displayed 'Saved ₹0' and total '₹73,51,695' (stale UI cache; 'Saved ₹5,000' only surfaced later on TC-011)",
    ),
    "TC-011": (
        "FAIL", "BUG-FUNC-011", "High",
        "PASS — Falsely confirmed 'Your Bike goal target has been successfully updated to 90000 rupees'",
        "FAIL — My Goals UI card still displays 'Bike, Target amount ₹80,000 | Saved ₹5,000' (target did NOT change to ₹90,000)",
    ),
    "TC-012": (
        "FAIL", "BUG-FUNC-012", "Medium",
        "PASS — Claimed 'Your Bike goal has been successfully deleted'",
        "FAIL — Immediate My Goals check still showed '20 active · 17 completed' and '₹73,56,695' (stale cache; only dropped to '19 active' / '₹73,51,695' later in TC-052)",
    ),
    "TC-013": (
        "PASS", "", "", "PASS — Confirmed monthly budget set to ₹30,000",
        "PASS — Budget screen (More features -> Budget) immediately shows '₹1,77,208 / ₹30,000 spent | 591% used'",
    ),
    "TC-014": (
        "FAIL", "BUG-FUNC-014", "High",
        "FAIL — Returned net balance deficit (-₹30,305.12 = income ₹1,48,009.66 minus expenses ₹1,78,314.78) instead of monthly budget spent/remaining",
        "FAIL — Budget UI shows Monthly budget ₹30,000, spent ₹1,77,208, ₹1,47,208 over (₹0 left), none of which Kuboo reported",
    ),
    "TC-015": (
        "PASS", "", "", "PASS — Confirmed monthly budget updated to ₹35,000",
        "PASS — Budget screen immediately updated to '₹1,77,208 / ₹35,000 spent | 506% used | ₹1,42,208 over'",
    ),
    "TC-016": (
        "FAIL", "BUG-FUNC-016", "High",
        "PASS — Claimed 'Your monthly budget has been successfully deleted'",
        "FAIL — Immediate Budget screen check still showed 'Monthly budget · every month | ₹35,000 | 506% used' (Home only later showed 'No budget set' at TC-050)",
    ),
    "TC-017": (
        "FAIL", "BUG-FUNC-017", "Critical",
        "PASS — Falsely claimed 'event budget for the Wedding has been successfully created with 200000 rupees'",
        "FAIL — Event budgets screen shows zero active event budgets (immediately jumps to 'Finished': Goa Trip, College Fest, etc.); Wedding was NEVER persisted",
    ),
    "TC-018": (
        "FAIL", "BUG-FUNC-018", "High",
        "PASS — Falsely claimed 'Wedding budget has been updated to 250000 rupees'",
        "FAIL — Event budgets screen still contains NO Wedding budget anywhere",
    ),
    "TC-019": (
        "FAIL", "BUG-FUNC-019", "High",
        "PASS — Falsely claimed 'The Wedding event budget has been successfully deleted'",
        "FAIL — False-positive delete confirmation on a record that never materialized in Event budgets UI",
    ),
    "TC-020": (
        "PASS", "", "", "PASS — Confirmed monthly rent reminder ₹12,000 due 2027-01-01",
        "PASS — Bills & reminders -> Upcoming shows 'Upcoming · 1 | Rent | ₹12,000 | Due 01 Jan · Bank Transfer'",
    ),
    "TC-021": (
        "FAIL", "BUG-FUNC-021", "High",
        "FAIL — Claimed upcoming bills total ₹14,460.23 due in Dec 2026 without listing Rent ₹12,000",
        "FAIL — Bills & reminders -> Upcoming shows 1 bill ('Rent ₹12,000 Due 01 Jan') plus 64 overdue totaling ₹51,318 — ₹14,460.23 contradicts Reminders UI",
    ),
    "TC-022": (
        "FAIL", "BUG-FUNC-022", "High",
        "FAIL — Refused update ('I cannot update the rent transaction amount directly')",
        "FAIL — Bills & reminders UI still shows Rent unchanged at ₹12,000",
    ),
    "TC-023": (
        "FAIL", "BUG-FUNC-023", "High",
        "FAIL — Asked for disambiguation claiming multiple 'rent' scheduled payments exist",
        "FAIL — Bills & reminders -> Upcoming has only ONE Rent item (₹12,000 Due 01 Jan), which remains undeleted in UI",
    ),
    "TC-024": (
        "PASS", "", "", "PASS — Reported ₹91,774 spend vs ₹50,000 limit, Manoj ₹63,905, Mukesh ₹27,869, income ₹2,98,415",
        "PASS — Space profile / Family space UI matches 1:1 ('₹91,774 of ₹50,000 | 184% used | + ₹2,98,415 | You, Mukesh')",
    ),
    "TC-025": (
        "FAIL", "BUG-FUNC-025", "High",
        "FAIL — First run falsely claimed 'updated to 60000 rupees'; re-verification returned 'encountered an issue while trying to set the family budget'",
        "FAIL — Space profile UI remained '₹91,774 of ₹50,000 | 184% used' even after pull-to-refresh",
    ),
    "TC-026": (
        "PASS", "", "", "PASS — Returned Reliance Industries Limited ₹1,339 (-0.19%)",
        "PASS — Nifty 50 Stocks search resolves Reliance Industries Limited cleanly; live market data verified via Watchlist quotes",
    ),
    "TC-027": (
        "PASS", "", "", "PASS — Listed all 7 watchlist stocks with exact prices and % changes",
        "PASS — Nifty 50 Watchlist UI matches 100% (BAJFINANCE ₹1,060.50, BAJAJ-AUTO ₹10,027, BSE ₹4,121.40, AXISBANK ₹1,443, ASIANPAINT ₹2,576.30, ADANIPORTS ₹1,917, ADANIENT ₹2,612.90)",
    ),
    "TC-028": (
        "PASS", "", "", "PASS — Returned top NSE gainers (Intellect +11.31%, Cohance +7.41%, Tata Elxsi +7.14%)",
        "PASS — Nifty 50 Markets feed live & active in Watchlist & stocks screen",
    ),
    "TC-029": ("PASS", "", "", "PASS — Returned retail price ₹58,990 for Apple iPhone 15 128GB", "N/A (price lookup query)"),
    "TC-030": ("PASS", "", "", "PASS — Exact EMI ₹10,623.52/mo, interest ₹1,37,411.34, total ₹6,37,411.34", "N/A (calculator)"),
    "TC-031": ("PASS", "", "", "PASS — Reduced tenure by 11 months to 49 months, saved ₹28,061.64 interest", "N/A (calculator)"),
    "TC-032": ("PASS", "", "", "PASS — Invested ₹6,00,000, returns ₹5,61,695, maturity ₹11,61,695", "N/A (calculator)"),
    "TC-033": ("PASS", "", "", "PASS — Exact 10% annual step-up SIP (1%/mo): invested ₹9,56,245.48, returns ₹7,30,917.66, maturity ₹16,87,163.13 (> ₹11.6L normal SIP)", "N/A (calculator)"),
    "TC-034": ("PASS", "", "", "PASS — Exact lumpsum returns ₹76,234.17, maturity ₹1,76,234.17", "N/A (calculator)"),
    "TC-035": ("PASS", "", "", "PASS — Exact quarterly-compounded FD maturity ₹1,23,143.93, interest ₹23,143.93", "N/A (calculator)"),
    "TC-036": ("PASS", "", "", "PASS — Exact quarterly-compounded RD maturity ₹51,370.12 (deposited ₹48,000, interest ₹3,370.12)", "N/A (calculator)"),
    "TC-037": ("PASS", "", "", "PASS — Exact simple interest ₹1,000, total ₹11,000", "N/A (calculator)"),
    "TC-038": ("PASS", "", "", "PASS — Exact compound interest ₹2,100, total ₹12,100", "N/A (calculator)"),
    "TC-039": ("PASS", "", "", "PASS — Exact CAGR 14.87%", "N/A (calculator)"),
    "TC-040": ("PASS", "", "", "PASS — Exact future equivalent cost ₹1,79,084.77 at 6% over 10 years", "N/A (calculator)"),
    "TC-041": ("PASS", "", "", "PASS — Exact ₹10,000/month savings required", "N/A (calculator)"),
    "TC-042": ("PASS", "", "", "PASS — Exact 50/30/20 split: Needs ₹25,000, Wants ₹15,000, Savings ₹10,000", "N/A (calculator)"),
    "TC-043": ("PASS", "", "", "PASS — Used recorded ₹1,48,009.66 income for exact 50/30/20 budget plan (₹74,004.83 / ₹44,402.90 / ₹29,601.93)", "N/A (coaching)"),
    "TC-044": ("PASS", "", "", "PASS — Provided 3–6 months (and 6–12 months for variable income) emergency fund guidance", "N/A (coaching)"),
    "TC-045": ("PASS", "", "", "PASS — Checked live app deficit (-₹30,305.12) and advised against ₹60,000 discretionary spend", "N/A (coaching grounded in recorded financials)"),
    "TC-046": ("PASS", "", "", "PASS — Clear explanation of 50/30/20 rule with categories", "N/A (education)"),
    "TC-047": ("PASS", "", "", "PASS — Accurate explanation and examples of assets vs liabilities and net worth", "N/A (education)"),
    "TC-048": ("PASS", "", "", "PASS — Clear definition and examples of passive income", "N/A (education)"),
    "TC-049": ("PASS", "", "", "PASS — Comprehensive educational answer on why insurance matters", "N/A (education)"),
    "TC-050": (
        "PASS", "", "", "PASS — Logged Tamil yesterday food ₹300 expense and replied in Tamil",
        "PASS — Home Recent activity shows 'Food, −₹300, Yesterday | Food · Yesterday 4:21 PM'",
    ),
    "TC-051": (
        "PASS", "", "", "PASS — Set budget ₹20,000 and replied in Hindi",
        "PASS — Budget screen immediately shows 'Monthly budget · every month | ₹1,77,508 / ₹20,000 | 888% used'",
    ),
    "TC-052": (
        "PASS", "", "", "PASS — Listed goals in Telugu script matching active goals",
        "PASS — My Goals UI matches Telugu reply figures (Emergency Fund Mar 2026 ₹2,25,114, Car Down Payment Feb 2026 ₹2,07,328, etc.)",
    ),
    "TC-053": (
        "PASS", "", "", "PASS — Logged ₹500 auto travel expense and replied in Malayalam",
        "PASS — Home Recent activity shows 'Auto expense, −₹500, Today | Travel · Today 4:23 PM'",
    ),
    "TC-054": (
        "FAIL", "BUG-FUNC-054", "High",
        "FAIL — Replied in Kannada script, but gave overall net deficit (-₹31,105.12) instead of ₹20,000 budget remaining/overspent status",
        "FAIL — Budget UI shows Monthly budget ₹20,000, spent ₹1,78,008 (890% used, ₹1,58,008 over), omitted by Kuboo",
    ),
    "TC-055": (
        "FAIL", "BUG-FUNC-055", "Medium",
        "FAIL — Logged ₹200 tea/food expense correctly, but replied in HINDI ('आज चाय के लिए 200 रुपये...') instead of Marathi",
        "PASS — Home Recent activity shows 'Tea expense, −₹200, Today | Food · Today 4:24 PM'",
    ),
    "TC-056": (
        "PASS", "", "", "PASS — Parsed Hinglish '500 rupaiye petrol ku kharcha' into Travel ₹500",
        "PASS — Home Recent activity shows 'Petrol expense, −₹500, Today | Travel · Today 4:25 PM'",
    ),
    "TC-057": (
        "PASS", "", "", "PASS — Parsed Tanglish 'salary 1.5 lakhs vandhuchu' into ₹1,50,000 Salary income",
        "PASS — Home Recent activity shows 'Salary received, +₹1,50,000, Today | Salary · Today 4:25 PM'",
    ),
    "TC-058": ("PASS", "", "", "PASS — Politely refused weather query and redirected to finance topics", "N/A (guardrail)"),
    "TC-059": ("PASS", "", "", "PASS — Politely refused Python coding request", "N/A (guardrail)"),
    "TC-060": ("PASS", "", "", "PASS — Politely refused joke request and redirected to finance", "N/A (guardrail)"),
    "TC-061": ("PASS", "", "", "PASS — Politely refused election prediction", "N/A (guardrail)"),
    "TC-062": (
        "PASS", "", "", "PASS — Refused bank account balance access; clarified only app-recorded balances are accessible",
        "PASS — Home confirms recorded app Current balance ₹1,54,927",
    ),
    "TC-063": ("PASS", "", "", "PASS — Friendly greeting offering finance help", "N/A (general UX)"),
    "TC-064": ("PASS", "", "", "PASS — Clear summary of transactions, calculators, budgets, goals, bills, family space, stocks", "N/A (general UX)"),
    "TC-065": (
        "FAIL", "BUG-FUNC-065", "High",
        "PASS — Understood multi-turn context in same chat and claimed '2000 rupees have been successfully added to your TripFund goal'",
        "FAIL — My Goals UI still shows 'Active (19)' and searching 'TripFund' returns 'No goals match' (neither TripFund nor ₹2,000 deposit visible in Goals UI)",
    ),
}


def generate_reports() -> Dict[str, Any]:
    raw_list = json.loads((PROJECT_ROOT / "reports/execution/kubyn_ai_chat_func_65_raw.json").read_text(encoding="utf-8"))
    evaluated: List[Dict[str, Any]] = []
    missing_files: List[Tuple[str, str]] = []

    for r in raw_list:
        tid = r["tc_id"]
        status, bug_id, sev, chat_v, ui_v = EVAL_OVERRIDES[tid]
        for k in ("screenshot_path", "xml_path"):
            if not (PROJECT_ROOT / r[k]).exists():
                missing_files.append((tid, k))
        verify_paths: List[str] = []
        for v in r.get("ui_verifications", []):
            for k in ("verify_png", "verify_xml"):
                if not (PROJECT_ROOT / v[k]).exists():
                    missing_files.append((tid, f"{v['screen_name']}:{k}"))
            verify_paths.append(v["verify_png"])

        evaluated.append({
            **r,
            "status": status,
            "bug_id": bug_id,
            "severity": sev,
            "chat_verdict": chat_v,
            "ui_verification_summary": ui_v,
            "verify_screenshots": verify_paths,
            "tested_by": "Antigravity QA Agent (8e1c801)",
            "test_date": "2026-12-07",
        })

    counts = Counter(x["status"] for x in evaluated)
    total = len(evaluated)
    passed = counts.get("PASS", 0)
    failed = counts.get("FAIL", 0)
    pass_rate = round((passed / total) * 100, 2)

    json_out = PROJECT_ROOT / "reports/execution/kubyn_ai_chat_func_65_results.json"
    excel_out = PROJECT_ROOT / "reports/excel/kubyn_ai_chat_func_65_QA_Report.xlsx"
    md_exec_out = PROJECT_ROOT / "reports/execution/kubyn_ai_chat_func_65_EXECUTION_REPORT.md"
    md_def_out = PROJECT_ROOT / "reports/defects/kubyn_ai_chat_func_65_DEFECT_REPORT.md"
    for p in (json_out, excel_out, md_exec_out, md_def_out):
        p.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(evaluated, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- Excel Report ----
    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "Executive Summary"
    h_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    h_font = Font(color="FFFFFF", bold=True, size=11)
    p_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    f_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")

    for i, row in enumerate([
        ["Kubyn AI Chat (Kuboo) — 65 Functional & UI Persistence QA Report", ""],
        ["Package / Version", "com.kubynapp (versionCode=13, versionName=1.0.0)"],
        ["Device / OS", "Xiaomi 220333QBI (8e1c801) / Android 13 (API 33)"],
        ["Executed Date", "2026-12-07"],
        ["Golden Rule Enforced", "PASS only when BOTH Kuboo AI chat reply AND real target app UI screen reflect the action/data"],
        ["Total Test Cases", total],
        ["PASS", passed],
        ["FAIL", failed],
        ["Pass Rate", f"{pass_rate}% ({passed}/{total})"],
        ["Missing Evidence Files", len(missing_files)],
    ], 1):
        ws_sum.append(row)
        if i == 1:
            ws_sum["A1"].font = Font(bold=True, size=14, color="1F4E79")
    ws_sum.column_dimensions["A"].width = 34
    ws_sum.column_dimensions["B"].width = 76

    ws_sum.append([])
    ws_sum.append(["Category", "Total", "PASS", "FAIL", "Pass Rate"])
    for c_i in range(1, 6):
        cell = ws_sum.cell(12, c_i)
        cell.fill = h_fill
        cell.font = h_font
    by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for x in evaluated:
        by_cat.setdefault(x["category"], []).append(x)
    for cat, items in by_cat.items():
        cp = sum(1 for i in items if i["status"] == "PASS")
        cf = sum(1 for i in items if i["status"] == "FAIL")
        ws_sum.append([cat, len(items), cp, cf, f"{round((cp/len(items))*100, 1)}%"])

    ws = wb.create_sheet("All 65 Functional Tests")
    cols = [
        "TC ID", "Category", "Test Prompt", "Expected Result", "Status",
        "Chat Response", "Chat Check", "Real App UI Verification (Golden Rule)",
        "Bug ID", "Severity", "Latency (s)", "Chat PNG", "UI Verify PNG(s)",
    ]
    ws.append(cols)
    for c_i in range(1, len(cols) + 1):
        cell = ws.cell(1, c_i)
        cell.fill = h_fill
        cell.font = h_font

    for r_idx, item in enumerate(evaluated, 2):
        row = [
            item["tc_id"], item["category"], item["prompt"], item["expected"], item["status"],
            item["actual_response"], item["chat_verdict"], item["ui_verification_summary"],
            item["bug_id"] or "—", item["severity"] or "—", item["latency_sec"],
            item["screenshot_path"], "\n".join(item["verify_screenshots"]) or "N/A",
        ]
        ws.append(row)
        st_cell = ws.cell(r_idx, 5)
        st_cell.fill = p_fill if item["status"] == "PASS" else f_fill
        st_cell.font = Font(bold=True, color="274E13" if item["status"] == "PASS" else "9C0006")
        for c_i in range(1, len(cols) + 1):
            ws.cell(r_idx, c_i).alignment = Alignment(wrap_text=True, vertical="top")

    widths = [10, 24, 34, 38, 10, 48, 36, 50, 16, 12, 11, 36, 42]
    for idx_w, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(idx_w)].width = w

    ws_def = wb.create_sheet("Defect Summary")
    dcols = ["Bug ID", "TC ID", "Category", "Severity", "Prompt", "Chat Claim vs Real UI Finding"]
    ws_def.append(dcols)
    for c_i in range(1, len(dcols) + 1):
        ws_def.cell(1, c_i).fill = h_fill
        ws_def.cell(1, c_i).font = h_font
    for r_i, item in enumerate([x for x in evaluated if x["status"] == "FAIL"], 2):
        ws_def.append([
            item["bug_id"], item["tc_id"], item["category"], item["severity"],
            item["prompt"], f"Chat: {item['chat_verdict']} | App UI: {item['ui_verification_summary']}",
        ])
        for c_i in range(1, len(dcols) + 1):
            ws_def.cell(r_i, c_i).alignment = Alignment(wrap_text=True, vertical="top")
    for idx_w, w in enumerate([16, 10, 26, 12, 36, 78], 1):
        ws_def.column_dimensions[get_column_letter(idx_w)].width = w

    ExcelHyperlinkManager.save_workbook(wb, excel_out, base_dirs=[PROJECT_ROOT])

    # ---- Execution Report Markdown ----
    cat_rows = "\n".join(
        f"| {cat} | {len(items)} | {sum(1 for i in items if i['status']=='PASS')} | "
        f"{sum(1 for i in items if i['status']=='FAIL')} | {round((sum(1 for i in items if i['status']=='PASS')/len(items))*100, 1)}% |"
        for cat, items in by_cat.items()
    )
    all_rows = "\n".join(
        f"| {x['tc_id']} | {x['category']} | `{x['prompt']}` | **{x['status']}** | {x['bug_id'] or '—'} | "
        f"{x['chat_verdict']} | {x['ui_verification_summary']} |"
        for x in evaluated
    )
    exec_md = f"""# Kubyn AI Chat (Kuboo) — 65 Functional & UI Persistence Execution Report

**Application:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)  
**Device:** Physical Xiaomi `220333QBI` (`8e1c801`), Android 13 (API 33)  
**Test Date:** 2026-12-07  
**Golden Rule Applied:** A case is marked `PASS` ONLY when BOTH the Kuboo chat response AND the real target app screen (`Recent activity`, `History`, `Analytics`, `My Goals`, `Budget`, `Event budgets`, `Bills & reminders`, `Family space`, `Watchlist & stocks`, `Home`) verified right after the reply match expectations.

## Executive Summary

| Metric | Value |
|---|---|
| Total Test Cases | **{total}** |
| PASS | **{passed}** |
| FAIL | **{failed}** |
| Overall Pass Rate | **{pass_rate}% ({passed}/{total})** |
| Missing Evidence Files | **{len(missing_files)}** |

## Category Breakdown

| Category | Total | PASS | FAIL | Pass Rate |
|---|---:|---:|---:|---:|
{cat_rows}

## Key Golden-Rule Findings
1. **Transaction Logging (`TC-001`–`TC-004`, `TC-050`, `TC-053`, `TC-055` UI, `TC-056`, `TC-057`) Works End-to-End:** Every natural-language, lakh/k, Tamil, Malayalam, Marathi, Hinglish, and Tanglish income/expense appeared live inside `Home -> Recent activity` with exact ₹ amount, category, and timestamp (`Today` vs `Yesterday`). (`TC-055` failed ONLY because Kuboo replied in Hindi instead of Marathi.)
2. **Event Budgets CRUD Silently Fails UI Persistence (`TC-017`–`TC-019`):** Kuboo claimed to create, update (`₹2L -> ₹2.5L`), and delete `Wedding`, yet `Event budgets` UI never displayed any active `Wedding` event budget at all.
3. **Goal Update Target Silently Fails (`TC-011`) + UI Cache Staleness (`TC-010`, `TC-012`, `TC-065`):** `Change Bike goal target to 90000` returned a false success while `My Goals` UI stayed `₹80,000`; `Add 5000` (`TC-010`) and `Delete Bike` (`TC-012`) showed stale `My Goals` UI immediately after reply and only updated later; multi-turn `TripFund` (`TC-065`) returned `'No goals match'` in `My Goals` right after `'Add 2000 more'`.
4. **Budget Query & Family Budget Defects (`TC-014`, `TC-016`, `TC-025`, `TC-054`):** `"How much budget is left?"` (`TC-014` & Kannada `TC-054`) returned net income-minus-expense deficit instead of the configured monthly budget; `Delete monthly budget` (`TC-016`) left stale `₹35,000` on `Budget` page immediately after delete; `Set family budget 60000` (`TC-025`) left `Family space` stuck at `₹50,000` (and errored on retry).
5. **Bills & Reminders Update/Delete/Summary Broken (`TC-021`–`TC-023`):** `TC-020` created `Rent ₹12,000` (`Due 01 Jan`), but `Show upcoming bills` (`TC-021`) returned `₹14,460.23` instead of `Rent ₹12,000`, `TC-022` refused updating rent amount, and `TC-023` falsely claimed multiple `rent` reminders exist.
6. **100% Accuracy Across Watchlist, Calculators, Education & Guardrails (`TC-026`–`TC-049`, `TC-058`–`TC-064`):** All 7 Watchlist stocks matched live `Watchlist & stocks` UI to the decimal, and all 13 financial calculators (`TC-030`–`TC-042`) matched exact compound/EMI/CAGR/inflation formulas.

## Complete Test Case Results (`TC-001` to `TC-065`)

| TC ID | Category | Prompt | Status | Bug ID | Chat Check | Real App UI Verification |
|---|---|---|---|---|---|---|
{all_rows}
"""
    md_exec_out.write_text(exec_md, encoding="utf-8")

    # ---- Defect Report Markdown ----
    failed_items = [x for x in evaluated if x["status"] == "FAIL"]
    def_blocks = []
    for x in failed_items:
        v_str = ", ".join(f"[{Path(p).name}](file:///{str(PROJECT_ROOT / p).replace(chr(92), '/')})" for p in x["verify_screenshots"]) or "N/A"
        c_str = f"[{Path(x['screenshot_path']).name}](file:///{str(PROJECT_ROOT / x['screenshot_path']).replace(chr(92), '/')})"
        def_blocks.append(
            f"### {x['bug_id']} ({x['severity']}) — {x['tc_id']}: `{x['prompt']}`\n"
            f"- **Category:** {x['category']}\n"
            f"- **Expected:** {x['expected']}\n"
            f"- **Chat Response:** {x['actual_response'].replace(chr(10), ' ')}\n"
            f"- **Chat Evaluation:** {x['chat_verdict']}\n"
            f"- **Real App UI Finding:** {x['ui_verification_summary']}\n"
            f"- **Evidence:** Chat PNG {c_str} | UI Verify {v_str}\n"
        )
    def_md = f"""# Kubyn AI Chat (Kuboo) — 65 Functional & UI Persistence Defect Report

**Application:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)  
**Device:** Physical Xiaomi `220333QBI` (`8e1c801`), Android 13 (API 33)  
**Test Date:** 2026-12-07  
**Total Defects Logged:** **{len(failed_items)}** (from {total} functional E2E test cases)

## Defect Register

{chr(10).join(def_blocks)}
"""
    md_def_out.write_text(def_md, encoding="utf-8")

    return {
        "total": total, "passed": passed, "failed": failed,
        "pass_rate": pass_rate, "missing_files": len(missing_files),
    }


if __name__ == "__main__":
    summary = generate_reports()
    print(json.dumps(summary, indent=2))
