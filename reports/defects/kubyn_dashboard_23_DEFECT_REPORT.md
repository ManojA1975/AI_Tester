# Kubyn Dashboard — Defect Report

Total Defects Logged: **2**

## BUG-DASH-001 (DASH-P-09) — Medium
- **Summary:** Decimal truncation/rounding inconsistency across Home Dashboard, Analytics, and History (₹1 mismatch)
- **Actual Behavior:** History displays exact paise (Balance ₹62,797.49, Income ₹48,009.66, Expense ₹21,944.78). Home Dashboard floors values (₹62,797 / ₹48,009 / ₹21,944), while Analytics rounds .66 and .78 upward (₹48,010 / ₹21,945), creating a ₹1 discrepancy across screens.
- **Expected Behavior:** Currency rounding/precision should be consistent across Dashboard, Analytics, and History.
- **Evidence:** `evidence/com.kubynapp/dashboard_23/screenshots/01_launch.png | 05_analytics.png | 10_analytics_income_dec.png | 13_history_loaded.png`

## BUG-DASH-002 (DASH-P-10) — Minor
- **Summary:** Home Dashboard 'DEC 2026' month pill (home-month) is unresponsive and does not open a month selector
- **Actual Behavior:** Tapping home-month ([486,421][646,474]) on Home Dashboard keeps DEC 2026 static with no picker dialog, whereas Analytics 'Choose month' opens a full month picker list (Dec 2026..Mar 2026).
- **Expected Behavior:** Tapping home-month should open a month selector matching Analytics or switch months cleanly.
- **Evidence:** `evidence/com.kubynapp/dashboard_23/screenshots/03_month_picker.png | 08_home_month_tap.png | 11_analytics_month_picker.png`
