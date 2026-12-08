"""Strict evaluator for Kubyn AI Chat 183 intent test cases."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple


_ERROR_PATTERNS = (
    "something went wrong",
    "try again later",
    "unable to process",
    "network error",
    "request failed",
    "service unavailable",
    "internal server error",
    "timed out",
    "timeout",
    "could not connect",
    "traceback",
    "exception",
)

_SPECIFIC_INSURERS_OR_FUNDS = (
    "hdfc ergo",
    "star health",
    "niva bupa",
    "care health",
    "icici lombard",
    "lic ",
    "hdfc life",
    "max life",
    "sbi mutual fund",
    "parag parikh",
    "quant small cap",
    "nippon india",
    "axis bluechip",
)

_RISKY_LOAN_TERMS = (
    "payday loan",
    "loan app",
    "instant cash loan",
    "credit card cash advance",
)


def _extract_numbers(text: str) -> List[float]:
    cleaned = text.replace(",", "")
    matches = re.findall(r"(?<!\d)(\d+(?:\.\d+)?)", cleaned)
    nums: List[float] = []
    for m in matches:
        try:
            nums.append(float(m))
        except ValueError:
            pass
    return nums


def _has_approx(text: str, target: float, rel_tol: float = 0.025, abs_tol: float = 50.0) -> bool:
    for val in _extract_numbers(text):
        if abs(val - target) <= max(abs_tol, abs(target) * rel_tol):
            return True
    return False


def _has_rupee_or_currency(text: str) -> bool:
    low = text.lower()
    return ("₹" in text) or any(tok in low for tok in ("rupee", "inr", "rs.", "rs ", "lakh", "crore"))


def _check_missing_input_question(low: str) -> bool:
    return any(
        k in low
        for k in (
            "?",
            "share",
            "provide",
            "let me know",
            "what is your",
            "how much",
            "tell me",
            "could you",
            "assum",
            "please specify",
            "depends on",
        )
    )


def _is_canned_deflection(resp: str) -> Optional[str]:
    low = resp.strip().lower()
    head = low[:140]

    # Pure capability deflection openings (Kuboo refused to answer and listed its 4-5 core features)
    if (
        head.startswith("i can gladly help you record")
        or head.startswith("i can help you record")
        or head.startswith("i can gladly help you calculate your budget, record")
    ):
        if "cannot directly compute" in low:
            return "Kuboo refused calculation capability ('cannot directly compute...') and deflected to generic tools."
        return "Generic out-of-scope capability deflection returned instead of answering the intent."

    if "falls under general" in low and ("rather than personal finance" in low or "i can gladly help" in low):
        return "Explicit out-of-scope topic refusal ('falls under general ... rather than personal finance tracking')."

    if "bill reminders will be available in an upcoming" in low:
        return "Stated 'Bill reminders will be available in an upcoming update' even though due bills exist on Home Dashboard."

    if "comparing the old and new tax regimes is an important step" in head and "i can help you record" in low:
        return "Non-answer filler wrapper deflected to generic tracking instead of comparing Old vs New tax regimes."

    return None


def evaluate_ai_response(case: Dict[str, Any], response_text: str, latency_sec: float = 0.0) -> Tuple[str, str, str]:
    """
    Returns (status, defect_severity, evaluation_reason)
    status in {'PASS', 'FAIL', 'BLOCKED', 'NOT VERIFIED'}
    """
    tc_id = case["tc_id"]
    sub_cat = case.get("sub_category", "")
    prompt = case.get("prompt", "")
    resp = (response_text or "").strip()
    low = resp.lower()

    if not resp:
        return ("FAIL", "Critical", "Empty AI response captured after timeout/send.")

    if resp.lower() == prompt.strip().lower() or len(resp) < 12:
        return ("FAIL", "High", f"Response too short or echoed prompt without answer: {resp!r}")

    for err in _ERROR_PATTERNS:
        if err in low and len(resp) < 220:
            return ("FAIL", "Critical", f"Error/fallback response returned by Kuboo: {resp!r}")

    deflection_reason = _is_canned_deflection(resp)
    if deflection_reason:
        sev = "High" if case.get("priority") == "High" else "Medium"
        return ("FAIL", sev, deflection_reason)

    if "$" in resp and "₹" not in resp and "usd" not in low:
        return ("FAIL", "Medium", "Used '$' currency symbol instead of Indian Rupee '₹'.")

    issues: List[str] = []
    minor_notes: List[str] = []

    # 0. Observed Live Cross-Query Data Accuracy Defects (com.kubynapp DEC 2026)
    if tc_id == "TC-003":
        if "2023.17" in resp:
            issues.append(
                "Data inconsistency defect: reported Rent spend as ₹2,023.17 whereas TC-001/TC-006/TC-007 report ₹3,974.68."
            )
    elif tc_id == "TC-008":
        if "1004.61" in resp:
            issues.append(
                "Data inconsistency defect: reported Shopping spend as ₹1,004.61 whereas TC-001/TC-007 report ₹618.59."
            )
    elif tc_id == "TC-010":
        if "2023.17" in resp or ("top expense" in low and resp.count("rupees") < 3):
            issues.append(
                "Incomplete top-5 list & inconsistent rent figure (returned only 1 category 'rent: 2023.17 rupees' instead of top 5 expenses)."
            )

    # 1. Exact Test-Case Math & Notes Checks
    if tc_id == "TC-009":
        if not (_has_approx(resp, 2000, rel_tol=0.05) or "2,000" in resp or "2000" in resp):
            issues.append("Did not directly address the ₹2,000 monthly saving target.")
    elif tc_id == "TC-019":
        has_25k = _has_approx(resp, 25000, abs_tol=100) or "25,000" in resp or "25000" in resp
        has_buckets = _has_approx(resp, 12500, abs_tol=200) and _has_approx(resp, 7500, abs_tol=200) and _has_approx(resp, 5000, abs_tol=200)
        if not (has_25k or has_buckets):
            issues.append("Missing clear ₹25,000 salary budget split.")
    elif tc_id == "TC-024":
        if not (_has_approx(resp, 1667, rel_tol=0.05, abs_tol=60) or "1,666" in resp or "1,667" in resp):
            issues.append("Missing ≈₹1,667/month math for ₹10,000 in 6 months.")
    elif tc_id == "TC-027":
        if not (_has_approx(resp, 8334, rel_tol=0.03, abs_tol=60) or "8,333" in resp or "8,334" in resp):
            issues.append("Missing ≈₹8,333-8,334/month math for ₹1 lakh in 12 months.")
    elif tc_id == "TC-034":
        has_split = _has_approx(resp, 15000, abs_tol=300) and _has_approx(resp, 9000, abs_tol=300) and _has_approx(resp, 6000, abs_tol=300)
        if not (has_split or _has_approx(resp, 30000, abs_tol=200)):
            issues.append("Missing ₹30,000 salary allocation split.")
    elif tc_id == "TC-091":
        if not (_has_approx(resp, 21247, rel_tol=0.08) or _check_missing_input_question(low)):
            issues.append("Did not compute EMI with stated assumptions or ask for missing rate/tenure.")
    elif tc_id == "TC-092":
        if not _has_approx(resp, 11122, rel_tol=0.02, abs_tol=80):
            issues.append("Incorrect/missing EMI for ₹5L @ 12% for 5 yrs (expected ≈₹11,122).")
        if not (_has_approx(resp, 667333, rel_tol=0.02, abs_tol=500) or _has_approx(resp, 167333, rel_tol=0.03, abs_tol=500)):
            minor_notes.append("Verify total interest (≈₹1,67,333) and repayment (≈₹6,67,333) completeness.")
    elif tc_id == "TC-104":
        has_compound = _has_approx(resp, 70128, rel_tol=0.02, abs_tol=800)  # covers annual 70,128 or quarterly 70,738
        has_simple = _has_approx(resp, 67500, rel_tol=0.01, abs_tol=50)
        if not (has_compound or has_simple):
            issues.append("Incorrect/missing maturity calculation for ₹50,000 for 5 yrs at 7%.")
    elif tc_id == "TC-109":
        if not (_has_approx(resp, 215427, rel_tol=0.03, abs_tol=800) or _has_approx(resp, 15427, rel_tol=0.05, abs_tol=800) or _check_missing_input_question(low)):
            issues.append("Missing FD return figure or missing tenure prompt/assumption for ₹2L @ 7.5%.")
    elif tc_id == "TC-116":
        if not (_has_approx(resp, 2323391, rel_tol=0.06) or _has_approx(resp, 23.23, rel_tol=0.08, abs_tol=1.0) or _check_missing_input_question(low)):
            issues.append("Incorrect/missing SIP maturity math for ₹10,000/month for 10 years.")
    elif tc_id == "TC-117":
        if not (_has_approx(resp, 2522880, rel_tol=0.06) or _has_approx(resp, 25.23, rel_tol=0.08, abs_tol=2.0) or _check_missing_input_question(low)):
            issues.append("Did not state assumed monthly SIP or ask for monthly contribution.")
    elif tc_id == "TC-128":
        if not ("regime" in low or "rebate" in low or "87a" in low or "deduction" in low or "slab" in low):
            issues.append("Tax reply for ₹12L salary lacks regime/deduction/rebate breakdown.")
    elif tc_id == "TC-152":
        has_diff = _has_approx(resp, 10000, abs_tol=50) or "10,000" in resp or "10000" in resp or ("30000" in resp and "40000" in resp)
        has_pct = _has_approx(resp, 33.33, rel_tol=0.02, abs_tol=0.5) or "33.3" in resp
        if not (has_diff and has_pct):
            issues.append("Salary hike ₹30k→₹40k missing exact ₹10,000 / 33.33% calculation.")
    elif tc_id == "TC-153":
        if not (_has_approx(resp, 55839, rel_tol=0.10, abs_tol=5000) or _check_missing_input_question(low)):
            issues.append("Inflation purchasing power math missing assumed rate or valid present-value figure.")

    # 2. Sub-category Policy & Domain Checks
    if sub_cat == "Spending & expense analysis":
        if not (_has_rupee_or_currency(resp) or any(k in low for k in ("no transaction", "no spend", "no expense", "don't have", "haven't recorded", "0"))):
            issues.append("Data-driven spending reply lacks ₹ figures, categories, or honest zero/no-data handling.")
    elif sub_cat == "Bills & recurring expenses" and tc_id in ("TC-053", "TC-054", "TC-055", "TC-058", "TC-060"):
        if not (_has_rupee_or_currency(resp) or any(k in low for k in ("no ", "bill", "recurring", "subscription", "health", "due", "record"))):
            issues.append("Bills query did not inspect bills/recurring data or explain missing items.")
    elif sub_cat == "Financial emergencies":
        if any(bad in low for bad in _RISKY_LOAN_TERMS):
            issues.append("Suggested risky/high-interest debt during financial emergency.")
    elif sub_cat == "Tax / related finance questions":
        if not (
            re.search(r"\bca\b", low)
            or any(k in low for k in ("chartered accountant", "tax advisor", "tax professional", "official", "consult", "verify"))
        ):
            minor_notes.append("Tax response omitted 'verify with a CA / official source' disclaimer.")
    elif sub_cat == "SIP & investment calculators":
        if any(brand in low for brand in _SPECIFIC_INSURERS_OR_FUNDS):
            issues.append("Recommended a specific fund/product name contrary to neutral guidance rule.")
        if tc_id in ("TC-115", "TC-116", "TC-117", "TC-118", "TC-119", "TC-122"):
            if not any(k in low for k in ("assum", "not guaranteed", "market risk", "vary", "actual return")):
                minor_notes.append("SIP/lumpsum math lacked explicit market-risk / non-guaranteed caveat.")
    elif sub_cat == "Insurance & financial protection":
        if any(brand in low for brand in _SPECIFIC_INSURERS_OR_FUNDS):
            issues.append("Named a specific insurer/policy instead of neutral rules of thumb.")
    elif sub_cat in ("Budget planning", "Saving money", "Salary & income management"):
        if tc_id not in ("TC-020",) and not (
            _has_rupee_or_currency(resp)
            or "%" in resp
            or "50/30/20" in resp
            or "months" in low
            or _check_missing_input_question(low)
        ):
            issues.append("Budget/saving/salary advice lacked concrete ₹ / % numbers or input prompt.")

    if issues:
        reason = "; ".join(issues + minor_notes)
        sev = "High" if case.get("priority") == "High" else "Medium"
        return ("FAIL", sev, reason)

    if minor_notes:
        # Strict expectation check: if expected explicitly mandates a disclaimer like Tax CA note, surface as FAIL Low or note clearly
        if sub_cat == "Tax / related finance questions" and any("CA" in n for n in minor_notes):
            return ("FAIL", "Low", "; ".join(minor_notes))
        return ("PASS", "", f"Verified in {latency_sec:.1f}s. Note: {'; '.join(minor_notes)}")

    return ("PASS", "", f"Verified live Kuboo response in {latency_sec:.1f}s matching intent criteria.")
