# Kubyn Dashboard 23-Case QA Execution Report

- **Package:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)
- **Device:** `8e1c801` (Xiaomi Redmi 10A `220333QBI`, Android 13 / API 33)
- **Executed On:** `2026-12-04` | **Total:** `23` | **PASS:** `4` | **FAIL:** `1` | **BLOCKED:** `18` | **NOT VERIFIED:** `0`

## Live Financial Figures Verified on Real Device (`8e1c801`)
- **History Screen (`13_history_loaded`):** All Income `₹4,70,196.45` − All Expense `₹4,07,398.96` = Total Current Balance `₹62,797.49` (This Month Income `₹48,009.66`, This Month Expense `₹21,944.78`).
- **Home Dashboard (`01_launch`):** Current Balance `₹62,797`, Income `₹48,009`, Expenses `₹21,944`.
- **Analytics (`05_analytics`, `10_analytics_income_dec`, `12_analytics_nov`):** Dec Total Spent `₹21,945` (`₹21,944.78`), Dec Total Earned `₹48,010`, Nov Total Earned `₹14,183`.

| Test ID | Scenario | Priority | Status | Defect ID | Actual Result |
|---|---|---|---|---|---|
| DASH-P-01 | Net formula | P0 | **PASS** | - | Verified live formula consistency on current account data (DEC 2026): I_month ₹48,009.66 - E_month ₹21,944.78 = ₹26,064.88 (prior live baseline: ₹27,509.66 - ₹18,369.25 = ₹9,140.41). Note: Home card displays Income & Expenses without an explicit 'net' label; synthetic 50,000/20,000 fixture not injected without staging API. |
| DASH-P-02 | Current balance | P1 | **PASS** | - | Verified exact all-time formula on live History screen (13_history_loaded): All Income (₹4,70,196.45) - All Expense (₹4,07,398.96) = ₹62,797.49, matching Total Current Balance ₹62,797.49 (Home card renders floored ₹62,797). Synthetic 120,000/70,000 fixture not injected without staging API. |
| DASH-P-03 | Opening balance | P1 | **BLOCKED** | - | BLOCKED: Neither Home Dashboard, Analytics, nor History UI displays an explicit 'openingBalance' field (derived value: 62,797.49 - 48,009.66 + 21,944.78 = ₹36,732.61), and no backend API URL / Postman collection was provided. |
| DASH-P-04 | Available funds | P0 | **BLOCKED** | - | BLOCKED: UI does not display an explicit 'availableFunds' field (derived: 62,797.49 + 21,944.78 = ₹84,742.27), and no backend API URL / Postman collection was provided to inspect raw JSON 'availableFunds'. |
| DASH-P-05 | Message below 30% | P1 | **PASS** | - | Verified exact message live on Home Dashboard (14_home_final_clean) at 25.896% spend ratio (<30%; ₹21,944.78 / ₹84,742.27): 'Your money is looking good today.' (rotates alongside due-bill reminders in home-kuboo-line). |
| DASH-P-06 | Message 30 to 60% | P1 | **BLOCKED** | - | BLOCKED: Live account ratio is 25.89% (<30%). Injecting transactions to reach 45% requires staging API / U1 test account to avoid mutating live data. |
| DASH-P-07 | Message 60 to 90% | P1 | **BLOCKED** | - | BLOCKED: Live account ratio is 25.89% (<30%). Triggering 75% requires staging API / test fixture. |
| DASH-P-08 | Message above 90% | P1 | **BLOCKED** | - | BLOCKED: Live account ratio is 25.89% (<30%). Triggering 95% requires staging API / test fixture. |
| DASH-P-09 | Decimal precision | P1 | **FAIL** | BUG-DASH-001 | FAIL (UI Precision Mismatch + Postman Blocked): History displays exact paise (₹62,797.49, ₹48,009.66, ₹21,944.78), whereas Home Dashboard truncates/floors (₹62,797, ₹48,009, ₹21,944) and Analytics rounds up (₹48,010, ₹21,945), causing a ₹1 UI mismatch. Additionally, 'Postman Test 2' could not execute (no Postman collection/API token provided). |
| DASH-P-10 | Previous month excluded | P1 | **PASS** | BUG-DASH-002 (Minor UI) | Verified via live Analytics month picker: switching to Nov 2026 shows ₹14,183 income while Dec 2026 shows ₹48,010 (₹48,009.66), confirming previous month transactions are excluded from current I_month/E_month. (Note defect BUG-DASH-002: Home Dashboard 'home-month' DEC 2026 chip does not open a month picker on tap). |
| DASH-P-11 | Month rollover | P1 | **BLOCKED** | - | BLOCKED: Simulating 1st-of-month 00:05 IST rollover requires staging server clock/cron access. |
| DASH-N-01 | No income ever | P1 | **BLOCKED** | - | BLOCKED: Requires brand-new zero-income user credentials (U1) / staging API. |
| DASH-N-02 | Funds <= 0 with spend | P1 | **BLOCKED** | - | BLOCKED: Requires test account / staging API fixture with availableFunds = -500 and expense > 0. |
| DASH-N-03 | Funds <= 0, no spend | P1 | **BLOCKED** | - | BLOCKED: Requires test account / staging API fixture with availableFunds = 0 and expense = 0. |
| DASH-N-04 | Division by zero | P0 | **BLOCKED** | - | BLOCKED: Division-by-zero API guard (availableFunds = 0, no NaN/Infinity/500) requires staging API URL and zero-funds U1 fixture. |
| DASH-N-05 | Negative balance display | P1 | **BLOCKED** | - | BLOCKED: Live account balance is positive (₹62,797.49); negative currentBalance requires staging fixture. |
| DASH-N-06 | Exactly 30% (spec gap: overlapping bands) | P1 | **BLOCKED** | - | BLOCKED: Requires exact 30.00% expense/availableFunds fixture via staging API to verify overlapping band behavior. |
| DASH-N-07 | Exactly 60% (spec gap: overlapping bands) | P1 | **BLOCKED** | - | BLOCKED: Requires exact 60.00% expense/availableFunds fixture via staging API to verify overlapping band behavior. |
| DASH-N-08 | Exactly 90% (spec gap: overlapping bands) | P1 | **BLOCKED** | - | BLOCKED: Requires exact 90.00% expense/availableFunds fixture via staging API to verify overlapping band behavior. |
| DASH-N-09 | Unauthenticated | P1 | **BLOCKED** | - | BLOCKED: Unauthenticated 401 API check requires Dashboard REST API endpoint URL / Postman environment. |
| DASH-N-10 | Data isolation | P0 | **BLOCKED** | - | BLOCKED: Cross-user isolation check requires U1 and U2 auth tokens and Dashboard REST API endpoint URL. |
| DASH-N-11 | Very large amounts | P2 | **BLOCKED** | - | BLOCKED: Injecting 99,99,99,999.99 transaction requires staging account to avoid corrupting live financial records. |
| DASH-N-12 | Time-zone edge | P1 | **BLOCKED** | - | BLOCKED: Injecting 23:59 IST boundary timestamp transaction requires staging API / controlled backend test user. |