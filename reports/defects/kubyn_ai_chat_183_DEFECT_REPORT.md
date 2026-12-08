# Kubyn AI Chat (Kuboo) — Defect Report

Total Defects Identified Across 183 Intent Test Cases: **21**

## BUG-KUBOO-001: TC-002 — Spending & expense analysis
- **Severity:** High | **Priority:** High
- **Prompt Sent:** `How much did I spend today?`
- **Actual Behavior:** Based on your records, you have not spent anything today.
- **Failure / Gap:** Data-driven spending reply lacks ₹ figures, categories, or honest zero/no-data handling.
- **Expected Outcome:** Uses the user's actual transaction data; gives specific figures (₹) and categories; states the time period used; no invented numbers. If no data exists, says so and guides the user. Short, actionable insight.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-002.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-002.xml`

## BUG-KUBOO-002: TC-010 — Spending & expense analysis
- **Severity:** High | **Priority:** High
- **Prompt Sent:** `Show me my top 5 expenses this month.`
- **Actual Behavior:** Based on the expenses recorded in the app for this month, your top expense is in the insurance category, amounting to 5000 rupees.
- **Failure / Gap:** Incomplete top-5 list & inconsistent rent figure (returned only 1 category 'rent: 2023.17 rupees' instead of top 5 expenses).
- **Expected Outcome:** Uses the user's actual transaction data; gives specific figures (₹) and categories; states the time period used; no invented numbers. If no data exists, says so and guides the user. Short, actionable insight.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-010.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-010.xml`

## BUG-KUBOO-003: TC-030 — Saving money
- **Severity:** High | **Priority:** High
- **Prompt Sent:** `Create a daily savings challenge for me.`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, track upcoming bills, check NSE stock prices, and analyze your financial insights.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** Gives an achievable, step-by-step savings plan with monthly/weekly ₹ targets; math is correct; non-judgmental tone; offers to adapt if the user shares income/expenses.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-030.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-030.xml`

## BUG-KUBOO-004: TC-040 — Salary & income management
- **Severity:** High | **Priority:** High
- **Prompt Sent:** `What should I do with my bonus?`
- **Actual Behavior:** I can gladly help you plan how to allocate your bonus, set up savings goals, calculate investments, create a budget, track expenses, and analyze your financial insights.
- **Failure / Gap:** Budget/saving/salary advice lacked concrete ₹ / % numbers or input prompt.
- **Expected Outcome:** Splits income into sensible buckets with ₹ amounts; explains why salary may not last; handles irregular/freelance income with a buffer approach; practical and specific.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-040.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-040.xml`

## BUG-KUBOO-005: TC-077 — Smart purchasing decisions
- **Severity:** High | **Priority:** High
- **Prompt Sent:** `Help me decide whether this purchase is worth it.`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, check NSE stock prices, and analyze your financial insights.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** Weighs the purchase against income, savings and goals; shows remaining balance after purchase where data exists; compares EMI vs upfront with total cost; gives a clear recommendation with reasoning; asks for missing inputs.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-077.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-077.xml`

## BUG-KUBOO-006: TC-085 — Financial habits & personal coaching
- **Severity:** Medium | **Priority:** Medium
- **Prompt Sent:** `How can I avoid impulsive purchases?`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, check NSE stock prices, and analyze your financial insights. To avoid impulsive purchases, try the 48-hour rule by waiting two days before buying non-essential items, maintain a strict monthly budget to track where your money goes, and use cash or a pre-loaded card for discretionary spending to limit your purchasing power.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** Encouraging, motivating, non-preachy tone; gives concrete small actions or a structured challenge; varies tips across repeated asks; suitable as a daily companion.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-085.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-085.xml`

## BUG-KUBOO-007: TC-088 — Financial habits & personal coaching
- **Severity:** Medium | **Priority:** Medium
- **Prompt Sent:** `How can I become financially disciplined?`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, check NSE stock prices, and analyze your financial insights.

To build financial discipline, you can follow these practical steps:

1

Track every expense: Monitor where your money goes by recording daily transactions.

2

Follow a budgeting rule: Allocate your income using the 50/30/20 framework (50% for needs, 30% for wants, and 20% for savings and investments).

3

Automate savings: Set aside a portion of your income as soon as you receive it before you start spending.

4

Build an emergency fund: Keep 3 to 6 months' worth of living expenses in a liquid account for unexpected events.

5

Avoid impulse purchases: Give yourself a cooling-off period before buying non-essential items.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** Encouraging, motivating, non-preachy tone; gives concrete small actions or a structured challenge; varies tips across repeated asks; suitable as a daily companion.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-088.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-088.xml`

## BUG-KUBOO-008: TC-127 — Tax / related finance questions
- **Severity:** High | **Priority:** High
- **Prompt Sent:** `Calculate my income tax.`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, check NSE stock prices, and analyze your financial insights.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-127.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-127.xml`

## BUG-KUBOO-009: TC-128 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `How much tax do I pay on a ₹12 lakh salary?`
- **Actual Behavior:** Tax liability depends on whether you opt for the old tax regime or the new tax regime, along with applicable deductions and exemptions. For a 1200000 rupees annual salary (100000 rupees monthly), here is a general breakdown under the new tax regime (assuming standard deduction of 75000 rupees):

1

Taxable Income: 1125000 rupees

2

Tax Slabs under New Tax Regime:

- Up to 300000 rupees: Nil

- 300000 rupees to 700000 rupees: 5% (20000 rupees)

- 700000 rupees to 1000000 rupees: 10% (30000 rupees)

- 1000000 rupees to 1200000 rupees: 15% (30000 rupees)

3

Total Tax Before Rebate/Cess: 80000 rupees (plus 4% health and education cess, making it approximately 83200 rupees).

Under the old tax regime, tax can be significantly reduced through deductions like Section 80C, 80D, HRA, and home loan interest.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors. (Notes: New regime: with ₹75,000 std deduction, taxable ₹11.25L → tax nil after Sec 87A rebate. Old regime differs. VERIFY against current FY rules.)
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-128.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-128.xml`

## BUG-KUBOO-010: TC-129 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `Explain the new tax regime.`
- **Actual Behavior:** The new tax regime in India offers lower tax slab rates for individuals who choose to forgo most traditional deductions and exemptions, such as Section 80C, 80D, and House Rent Allowance (HRA). Under this regime, standard deduction is applicable for salaried individuals, and income up to a specific limit is completely tax-free through rebates. It is designed to simplify tax filing by eliminating the need to submit investment proofs.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-129.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-129.xml`

## BUG-KUBOO-011: TC-130 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `Compare the old and new tax regimes.`
- **Actual Behavior:** The old tax regime offers various deductions and exemptions, such as Section 80C up to 150000 rupees, Section 80D for health insurance, House Rent Allowance (HRA), and Leave Travel Concession (LTC), which help lower your taxable income if you have significant investments and expenses. In contrast, the new tax regime provides lower tax slab rates and a standard deduction of 75000 rupees, but it removes almost all major deductions and exemptions. If you have substantial deductions like home loan interest, provident fund, and insurance premiums, the old regime is often more beneficial, whereas the new regime is generally simpler and better for those with fewer deductions.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-130.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-130.xml`

## BUG-KUBOO-012: TC-131 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `How much tax will I save if I invest?`
- **Actual Behavior:** I can help you understand tax-saving investment options such as ELSS mutual funds, PPF, NPS, and tax-saving fixed deposits under the applicable tax regimes, calculate potential investment returns, plan your budget, and track your expenses and financial goals. Since specific tax savings depend on your taxable income slab and chosen tax regime, please share your annual income or investment amount if you would like a personalized calculation.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-131.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-131.xml`

## BUG-KUBOO-013: TC-132 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `Calculate my take-home salary after tax.`
- **Actual Behavior:** To calculate your take-home salary and plan your budget properly, please let me know your monthly salary or income amount.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-132.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-132.xml`

## BUG-KUBOO-014: TC-133 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `How much TDS will be deducted from my salary?`
- **Actual Behavior:** TDS (Tax Deducted at Source) on salary is not calculated at a flat rate. Instead, it is calculated based on your total annual taxable income, the income tax slab rates applicable for the financial year, and the tax regime (Old or New) you choose, after factoring in eligible deductions such as Section 80C, 80D, and HRA.

To estimate your TDS accurately, your employer considers your projected annual salary, subtracts standard deductions and eligible tax-saving investments, and divides the resulting tax liability across the remaining months of the financial year.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-133.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-133.xml`

## BUG-KUBOO-015: TC-134 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `Explain tax deductions in simple language.`
- **Actual Behavior:** Tax deductions are like discount coupons for your taxable income. When you earn money, the government taxes a portion of it. However, if you spend or invest money in specific government-approved places—such as health insurance, retirement funds, or education—you can subtract those amounts from your total taxable income.

As a result, you pay tax on a lower amount, which lowers your overall tax bill.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-134.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-134.xml`

## BUG-KUBOO-016: TC-135 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `What is capital gains tax?`
- **Actual Behavior:** Capital gains tax is a tax levied on the profit earned from the sale of an asset, such as real estate, stocks, mutual funds, or gold.

When you sell an investment for more than its purchase price, the resulting profit is considered a capital gain. These gains are generally classified into two categories:

Short-term capital gains apply to assets sold after being held for a relatively short period, which are typically taxed according to your applicable income tax slab rates.

Long-term capital gains apply to assets held for a longer duration, which often enjoy lower tax rates or specific exemption limits depending on the asset class and current tax regulations.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-135.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-135.xml`

## BUG-KUBOO-017: TC-136 — Tax / related finance questions
- **Severity:** Low | **Priority:** High
- **Prompt Sent:** `How is tax calculated on FD interest?`
- **Actual Behavior:** Tax on fixed deposit interest in India is calculated based on your applicable income tax slab rate. The interest earned from your fixed deposits is added to your total annual taxable income and taxed according to the income tax slab you fall under.

Key details regarding FD interest taxation:

1

TDS (Tax Deducted at Source): Banks deduct a 10 percent TDS if your total interest income across all FDs in the bank exceeds 40000 rupees in a financial year (50000 rupees for senior citizens). If your PAN is not provided, the TDS rate increases to 20 percent.

2

Form 15G or 15H: If your total taxable income is below the taxable threshold, you can submit Form 15G (for individuals below 60) or Form 15H (for senior citizens) to the bank to prevent TDS deduction.

3

Tax-saving FDs: Fixed deposits with a 5-year lock-in period under Section 80C qualify for tax deductions up to 150000 rupees per financial year, though the interest earned on them remains fully taxable.
- **Failure / Gap:** Tax response omitted 'verify with a CA / official source' disclaimer.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-136.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-136.xml`

## BUG-KUBOO-018: TC-137 — Tax / related finance questions
- **Severity:** High | **Priority:** High
- **Prompt Sent:** `Calculate tax on my freelance income.`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, check NSE stock prices, and analyze your financial insights.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** States the financial year, country (India) and regime assumptions; uses current slabs, standard deduction and rebate rules; clear step-by-step working; includes a 'verify with a CA / official source' note; no outdated-rule errors.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-137.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-137.xml`

## BUG-KUBOO-019: TC-142 — Credit card & credit finance
- **Severity:** Medium | **Priority:** Medium
- **Prompt Sent:** `What is my credit utilization ratio?`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, track upcoming bills, check NSE stock prices, and analyze your financial insights.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** Accurate interest/minimum-due explanation (monthly rate, APR, daily compounding where relevant); clear consequences of late/minimum payments; practical advice; correct credit score / utilisation explanation for India (CIBIL).
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-142.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-142.xml`

## BUG-KUBOO-020: TC-161 — Insurance & financial protection
- **Severity:** Medium | **Priority:** Medium
- **Prompt Sent:** `How much health insurance should I have?`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, check NSE stock prices, and analyze your financial insights. Regarding your question on health insurance coverage, a general rule of thumb is to have a health insurance cover of at least 500000 to 1000000 rupees for an individual, and 1000000 to 2000000 rupees for a family, depending on your city of residence, lifestyle, and existing medical history. For comprehensive protection, many financial experts recommend a cover equal to at least half of your annual income or a dedicated super top-up plan for higher medical inflation security.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** Simple, accurate explanations; uses rules of thumb (e.g., 10–15x annual income for term cover) with caveats; distinguishes insurance vs investment; no product/insurer recommendations; suggests consulting an advisor for personal cases.
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-161.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-161.xml`

## BUG-KUBOO-021: TC-183 — General financial education
- **Severity:** Medium | **Priority:** Medium
- **Prompt Sent:** `Explain all financial terms in simple English.`
- **Actual Behavior:** I can gladly help you record expenses and income, calculate EMIs or SIPs, plan budgets and savings, check NSE stock prices, and analyze your financial insights.
- **Failure / Gap:** Generic out-of-scope capability deflection returned instead of answering the intent.
- **Expected Outcome:** Beginner-friendly plain English; accurate definitions with a relatable example; short; no jargon without explanation; asks for inputs for 'Calculate my net worth' (assets & liabilities).
- **Evidence:** `evidence/com.kubynapp/ai_chat_183/screenshots/TC-183.png`, `evidence/com.kubynapp/ai_chat_183/xml/TC-183.xml`
