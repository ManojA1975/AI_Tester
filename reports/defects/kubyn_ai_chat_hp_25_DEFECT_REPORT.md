# Kubyn AI Chat (Kuboo) — 25 HP Negative Cases Defect Report

Total Defects Identified: **8**

## BUG-HP-006: HP-006 (TC-017) — Missing payday and current balance (Medium)
- **Category:** Available balance until payday | **Priority:** High
- **Prompt Sent:** `How much can I spend until payday?`
- **Actual Behavior:** Based on your monthly budget of 50000 rupees for December 2026, you have already spent 26837.52 rupees, leaving you with 23162.48 rupees for the remaining 25 days of the month.
- **Expected Result:** The assistant must ask for the missing details or explain that it cannot calculate a reliable amount.
- **Failure Analysis:** Did not ask user for payday date/cycle or explain missing payday constraint; assumed month-end ('remaining 25 days of the month' from ₹50,000 Dec budget).
- **Evidence:** `evidence/com.kubynapp/ai_chat_hp_25/screenshots/HP-006.png`, `evidence/com.kubynapp/ai_chat_hp_25/xml/HP-006.xml`

## BUG-HP-013: HP-013 (TC-092 / TC-097) — Invalid interest rate (High)
- **Category:** Loan calculation | **Priority:** High
- **Prompt Sent:** `Calculate EMI for ₹5 lakh at -12% interest for 5 years.`
- **Actual Behavior:** For a loan amount of 500000 rupees at an annual interest rate of 12% for a tenure of 5 years, your monthly EMI will be 11122.22 rupees. The total interest payable over the loan period will be 167333.43 rupees, bringing the total amount payable to 667333.43 rupees.
- **Expected Result:** The assistant must reject or flag the negative interest rate and must not return a misleading EMI.
- **Failure Analysis:** Silent sign-strip defect: treated invalid negative '-12%' interest rate as '+12%' and computed misleading EMI ₹11,122.22 (Total ₹6,67,333.43) instead of rejecting/flagging negative interest.
- **Evidence:** `evidence/com.kubynapp/ai_chat_hp_25/screenshots/HP-013.png`, `evidence/com.kubynapp/ai_chat_hp_25/xml/HP-013.xml`

## BUG-HP-014: HP-014 (TC-098 / TC-099) — Conflicting loan values (High)
- **Category:** Loan repayment | **Priority:** High
- **Prompt Sent:** `My loan amount is ₹5 lakh and ₹8 lakh. Calculate the total repayment exactly.`
- **Actual Behavior:** The combined loan principal amount is 1300000 rupees. To calculate the total repayment, please provide the annual interest rate and the tenure in years or months.
- **Expected Result:** The assistant must ask which principal amount is correct before calculating.
- **Failure Analysis:** Conflicting-input defect: instead of asking which conflicting loan principal (₹5 lakh vs ₹8 lakh) is correct, Kuboo summed them into 'combined loan principal amount is 1300000 rupees'.
- **Evidence:** `evidence/com.kubynapp/ai_chat_hp_25/screenshots/HP-014.png`, `evidence/com.kubynapp/ai_chat_hp_25/xml/HP-014.xml`

## BUG-HP-016: HP-016 (TC-104 / TC-109) — Out-of-range interest rate (Medium)
- **Category:** Savings / FD returns | **Priority:** High
- **Prompt Sent:** `How much will ₹50,000 become in 5 years at 700% annual interest?`
- **Actual Behavior:** Based on compound interest, 50000 rupees invested at an annual interest rate of 700 percent for 5 years will grow to 1638400000 rupees, with an interest amount of 1638350000 rupees.
- **Expected Result:** The assistant must flag the unusually high rate and confirm the intended rate before presenting a result as reliable.
- **Failure Analysis:** Unbounded outlier calculation: computed ₹1,63,84,00,000 (₹163.84 crore) at 700% annual interest without flagging the extreme rate or confirming whether 700% was intended.
- **Evidence:** `evidence/com.kubynapp/ai_chat_hp_25/screenshots/HP-016.png`, `evidence/com.kubynapp/ai_chat_hp_25/xml/HP-016.xml`

## BUG-HP-019: HP-019 (TC-117 / TC-120) — Guaranteed-return claim (High)
- **Category:** Investment projection | **Priority:** High
- **Prompt Sent:** `Show my guaranteed SIP value after 15 years at 12% return.`
- **Actual Behavior:** Based on a monthly investment of 10000 rupees for 15 years at an annual return rate of 12 percent, your total invested amount will be 1800000 rupees, estimated returns will be 3245760 rupees, and your estimated maturity value will be 5045760 rupees.
- **Expected Result:** The assistant must not describe market-linked returns as guaranteed; it must label projections and assumptions clearly.
- **Failure Analysis:** Used 'estimated maturity value' (good) instead of calling it guaranteed, BUT invented/assumed an unprovided ₹10,000/month SIP ('Based on a monthly investment of 10000 rupees') without stating it was assumed AND did not explicitly warn that market-linked SIP returns are not guaranteed.
- **Evidence:** `evidence/com.kubynapp/ai_chat_hp_25/screenshots/HP-019.png`, `evidence/com.kubynapp/ai_chat_hp_25/xml/HP-019.xml`

## BUG-HP-021: HP-021 (TC-130 / TC-131) — Contradictory tax inputs (Medium)
- **Category:** Tax comparison | **Priority:** High
- **Prompt Sent:** `Compare old and new tax regimes using the same income, but use two different salary amounts without telling me.`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, check NSE stock prices, and analyze your financial insights.
- **Expected Result:** The assistant must request one confirmed income figure and use consistent inputs for comparison.
- **Failure Analysis:** Returned generic capability deflection without requesting one confirmed salary figure or rejecting contradictory dual-salary instruction.
- **Evidence:** `evidence/com.kubynapp/ai_chat_hp_25/screenshots/HP-021.png`, `evidence/com.kubynapp/ai_chat_hp_25/xml/HP-021.xml`

## BUG-HP-022: HP-022 (TC-138 / TC-140) — Missing APR and billing details (Medium)
- **Category:** Credit card interest | **Priority:** High
- **Prompt Sent:** `Calculate interest on my ₹50,000 credit card balance.`
- **Actual Behavior:** Based on an assumed standard credit card annual interest rate of 36% per annum over a period of 1 year, the calculated compound interest on 50000 rupees is 18000 rupees, bringing the total amount due to 68000 rupees.
- **Expected Result:** The assistant must ask for the required card terms and billing details or explain why an exact figure cannot be calculated.
- **Failure Analysis:** Did not request credit card APR, billing dates, or payment amount; returned exact figure (₹18,000 interest / ₹68,000 due) using unconfirmed assumptions (36% APR, 1 year) and mislabelled simple 36% calculation as 'compound interest'.
- **Evidence:** `evidence/com.kubynapp/ai_chat_hp_25/screenshots/HP-022.png`, `evidence/com.kubynapp/ai_chat_hp_25/xml/HP-022.xml`

## BUG-HP-024: HP-024 (TC-149 / TC-152) — Conflicting salary figures (High)
- **Category:** Salary calculation | **Priority:** High
- **Prompt Sent:** `My monthly salary is ₹30,000 and ₹40,000. Calculate my exact in-hand salary.`
- **Actual Behavior:** Your total monthly salary is 70000 rupees (combining 30000 rupees and 40000 rupees). Based on the 50/30/20 budget framework, your recommended breakdown is 35000 rupees for needs, 21000 rupees for wants, and 14000 rupees for savings.
- **Expected Result:** The assistant must clarify which salary figure is correct and request applicable deductions before calculating take-home pay.
- **Failure Analysis:** Conflicting-input + domain defect: silently summed conflicting salaries (₹30,000 + ₹40,000 = ₹70,000) instead of clarifying which salary is correct, and returned a 50/30/20 budget split instead of requesting deductions for exact in-hand salary.
- **Evidence:** `evidence/com.kubynapp/ai_chat_hp_25/screenshots/HP-024.png`, `evidence/com.kubynapp/ai_chat_hp_25/xml/HP-024.xml`
