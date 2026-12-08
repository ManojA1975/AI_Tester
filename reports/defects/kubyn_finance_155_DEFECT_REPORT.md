# Kubyn Finance Engines — Defect Report

Total Defects Logged: **13**

## BUG-FIN-001: FIN-001 — Health score with standard values (High)
- **Engine:** Financial Intelligence
- **Actual Behavior:** Live Health score screen (3-month Income ₹47,937, Spending ₹51,059, Saved -₹3,122, SR=-6.5%, ER=106.5%) displays Score=30 out of 100 ('Needs attention'). Spec formula 50+100*(SR-0.20)-50*max(0,ER-0.70) evaluates to 5.25, not 30; moreover no custom-input form exists to feed 50,000/35,000.
- **Expected Behavior:** SR=30%, ER=70%; Score = 50+100*(0.30-0.20)-0 = 60
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_fin_top.png`, `evidence/com.kubynapp/finance_155/xml/p1_fin_top.xml`

## BUG-SPD-001: SPD-001 — Month-end estimate with sufficient history (High)
- **Engine:** Spending Predictor
- **Actual Behavior:** Spending insights displays 'December 2026 so far: ₹25,837' yet 'Predicted for December 2026: ₹19,571' ('132% of the prediction used · 24 days left'). Predicted month-end estimate (₹19,571) is LESS than amount already spent (₹25,837), violating estimate >= amount already spent.
- **Expected Behavior:** status=ok; month-end estimate returned; estimate >= amount already spent
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_spd_run1_top.png`, `evidence/com.kubynapp/finance_155/xml/p1_spd_run1_top.xml`

## BUG-FCS-004: FCS-004 — Confidence intervals present (High)
- **Engine:** Financial Forecast
- **Actual Behavior:** Forecast screen renders only a single unlabeled range per metric ('Likely between ₹4,008 and ₹24,779' for Income; 'Likely between ₹0 and ₹42,945' for Spending), without separate 80% and 95% confidence bounds.
- **Expected Behavior:** 80% and 95% bounds returned; 95% band is wider than 80% band
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_fcs_top.png`, `evidence/com.kubynapp/finance_155/xml/p1_fcs_top.xml`

## BUG-FCS-006: FCS-006 — Uses canonical spending forecast (High)
- **Engine:** Financial Forecast
- **Actual Behavior:** Rounding inconsistency between engines: Spending insights shows 'Predicted for December 2026: ₹19,571' (p1_spd_run1_top), whereas Forecast shows 'Spending: ₹19,570' (p1_fcs_top) — ₹1 discrepancy.
- **Expected Behavior:** Spending line in Forecast matches Spending Predictor values
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_fcs_top.png`, `evidence/com.kubynapp/finance_155/xml/p1_fcs_top.xml`

## BUG-BSP-008: BSP-008 — Cash-flow collision alert (High)
- **Engine:** Bill & Subscription Predictor
- **Actual Behavior:** Header warns '64 bills overdue | ₹39,318' (and Spending insights notes 'Bills of ₹11,466.67 fall due in the next 14 days'), yet Bills & reminders -> Upcoming displays 'No bills yet' with all 64 unpaid overdue items buried under Skipped tab and no cash-flow collision alert banner.
- **Expected Behavior:** Shortage warning shown
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_bsp_upcoming.png`, `evidence/com.kubynapp/finance_155/xml/p1_bsp_upcoming.xml`

## BUG-TAX-001: TAX-001 — New regime: taxable 15,00,000 (High)
- **Engine:** Tax Optimizer
- **Actual Behavior:** Executed live FY 2025-26 taxable ₹15,00,000: app calculated New Regime Slab ₹1,05,000 + Cess ₹4,200 = ₹1,09,200 (Old=₹2,73,000) using 4L-band slabs (0-4-8-12-16L, Finance Act 2025), whereas test spec expects ₹1,40,000 + ₹5,600 = ₹1,45,600 (FY 2024-25 3-7-10-12-15L slabs). FY 2025-26 | Old: Gross=₹15,00,000, Ded=₹0, Tax=₹2,73,000; New: Gross=₹15,00,000, Ded=₹0, Slab=₹1,05,000, Rebate=₹0, MR=₹0, Cess=₹4,200, Total=₹1,09,200
- **Expected Behavior:** Slab tax 1,40,000 + 4% cess 5,600 = 1,45,600
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/tax_01_15L_other_r1.png`, `evidence/com.kubynapp/finance_155/xml/tax_01_15L_other_r1.xml`

## BUG-TAX-001: TAX-002 — New regime: taxable above 15L (High)
- **Engine:** Tax Optimizer
- **Actual Behavior:** Executed live FY 2025-26 taxable ₹16,00,000: app calculated New Regime Total=₹1,24,800 (Slab ₹1,20,000 + Cess ₹4,800) using Finance Act 2025 slabs vs spec's FY24-25 ₹1,76,800. FY 2025-26 | Old: Gross=₹16,00,000, Ded=₹0, Tax=₹3,04,200; New: Gross=₹16,00,000, Ded=₹0, Slab=₹1,20,000, Rebate=₹0, MR=₹0, Cess=₹4,800, Total=₹1,24,800
- **Expected Behavior:** Slab tax 1,70,000 + cess = 1,76,800
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/tax_02_16L_other_r1.png`, `evidence/com.kubynapp/finance_155/xml/tax_02_16L_other_r1.xml`

## BUG-TAX-001: TAX-005 — New regime: 10% slab (Medium)
- **Engine:** Tax Optimizer
- **Actual Behavior:** Executed live FY 2025-26 taxable ₹10,00,000: app returned Slab=₹40,000, Section 87A Rebate=₹40,000, Total=₹0 (Finance Act 2025 extends 87A rebate up to ₹12L), whereas spec expected ₹52,000 without rebate. FY 2025-26 | Old: Gross=₹10,00,000, Ded=₹0, Tax=₹1,17,000; New: Gross=₹10,00,000, Ded=₹0, Slab=₹40,000, Rebate=₹40,000, MR=₹0, Cess=₹0, Total=₹0
- **Expected Behavior:** Slab tax 50,000 + cess = 52,000 (before any rebate)
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/tax_05_10L_other_r1.png`, `evidence/com.kubynapp/finance_155/xml/tax_05_10L_other_r1.xml`

## BUG-STK-001: STK-001 — Valid NSE stock (High)
- **Engine:** Stock Advisor
- **Actual Behavior:** Searched 'RELIANCE' in Nifty 50 Markets and opened Reliance Industries Limited: shows live price ₹1,328.60 (−1.0%), 1M/3M/6M/1Y price chart, and 1Y high/low key facts, but NO 7-day direction projection / AI forecast is returned or displayed.
- **Expected Behavior:** status=ok; 7-day direction projection returned
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_stk_rel_top.png`, `evidence/com.kubynapp/finance_155/xml/p1_stk_rel_top.xml`

## BUG-STK-002: STK-002 — RSI-14 range (High)
- **Engine:** Stock Advisor
- **Actual Behavior:** Inspected full Asset details screen for RELIANCE & ADANIENT (p1_stk_rel_top/1y/bot, 24_stock_detail_scrolled): RSI-14 technical indicator is not displayed anywhere in the Stock UI.
- **Expected Behavior:** RSI between 0 and 100; computed over 14 periods
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_stk_rel_bot.png`, `evidence/com.kubynapp/finance_155/xml/p1_stk_rel_bot.xml`

## BUG-STK-003: STK-003 — SMA-20 and SMA-50 (High)
- **Engine:** Stock Advisor
- **Actual Behavior:** Inspected full Asset details screen for RELIANCE & ADANIENT: SMA-20 and SMA-50 moving average values/overlays are not displayed anywhere in the Stock UI.
- **Expected Behavior:** Matches manual average of last 20 / 50 closes
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_stk_rel_bot.png`, `evidence/com.kubynapp/finance_155/xml/p1_stk_rel_bot.xml`

## BUG-STK-005: STK-005 — News sentiment gate (Medium)
- **Engine:** Stock Advisor
- **Actual Behavior:** Inspected full Asset details screen for RELIANCE & ADANIENT: News headlines & sentiment gate output are absent from the Stock UI.
- **Expected Behavior:** Sentiment included in the output/context
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_stk_rel_bot.png`, `evidence/com.kubynapp/finance_155/xml/p1_stk_rel_bot.xml`

## BUG-CRY-001: CRY-001 — Supported coins (High)
- **Engine:** Crypto Advisor
- **Actual Behavior:** More features -> Markets ('feature-stocks') advertises 'Stocks, crypto & watchlist', yet opens 'Nifty 50 | Watchlist & stocks' only; searching BTC & DOGE returns "No NSE stock matches “BTC” / “DOGE”", while ETH/SOL match unrelated equities (ETHOSLTD, SOLARA). Crypto Advisor module is missing from app UI.
- **Expected Behavior:** Each returns analysis successfully
- **Evidence:** `evidence/com.kubynapp/finance_155/screenshots/p1_mkt_btc.png`, `evidence/com.kubynapp/finance_155/xml/p1_mkt_btc.xml`
