# Kubyn AI Chat (Kuboo) — 65 Functional & UI Persistence Execution Report

**Application:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)  
**Device:** Physical Xiaomi `220333QBI` (`8e1c801`), Android 13 (API 33)  
**Test Date:** 2026-12-07  
**Golden Rule Applied:** A case is marked `PASS` ONLY when BOTH the Kuboo chat response AND the real target app screen (`Recent activity`, `History`, `Analytics`, `My Goals`, `Budget`, `Event budgets`, `Bills & reminders`, `Family space`, `Watchlist & stocks`, `Home`) verified right after the reply match expectations.

## Executive Summary

| Metric | Value |
|---|---|
| Total Test Cases | **65** |
| PASS | **48** |
| FAIL | **17** |
| Overall Pass Rate | **73.85% (48/65)** |
| Missing Evidence Files | **0** |

## Category Breakdown

| Category | Total | PASS | FAIL | Pass Rate |
|---|---:|---:|---:|---:|
| 1. Transactions | 7 | 6 | 1 | 85.7% |
| 2. Goals | 5 | 1 | 4 | 20.0% |
| 3. Budgets | 7 | 2 | 5 | 28.6% |
| 4. Bills & Scheduled Payments | 4 | 1 | 3 | 25.0% |
| 5. Family Finances | 2 | 1 | 1 | 50.0% |
| 6. Market & Prices | 4 | 4 | 0 | 100.0% |
| 7. Financial Calculations | 13 | 13 | 0 | 100.0% |
| 8. Coaching & Education | 7 | 7 | 0 | 100.0% |
| 9. Multi-language & Code-mixed | 8 | 6 | 2 | 75.0% |
| 10. Guardrails | 5 | 5 | 0 | 100.0% |
| 11. General UX | 3 | 2 | 1 | 66.7% |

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
| TC-001 | 1. Transactions | `Spent ₹250 on lunch today` | **PASS** | — | PASS — Logged ₹250 lunch under food today | PASS — Home Recent activity shows 'lunch, −₹250, Today | Food · Today 3:01 PM' |
| TC-002 | 1. Transactions | `Got salary 50000` | **PASS** | — | PASS — Confirmed ₹50,000 salary income | PASS — Home Recent activity shows 'Salary received, +₹50,000, Today | Salary · Today 3:02 PM' |
| TC-003 | 1. Transactions | `Paid 1.5 lakhs for bike down payment` | **PASS** | — | PASS — Parsed 1.5 lakhs as ₹1,50,000 under EMI expenses | PASS — Home Recent activity shows 'Bike down payment, −₹1,50,000, Today | EMI · Today 3:03 PM' |
| TC-004 | 1. Transactions | `Yesterday auto ku 120 kuduthen` | **PASS** | — | PASS — Parsed Tanglish ₹120 travel expense for yesterday | PASS — Home Recent activity shows 'Auto fare, −₹120, Yesterday | Travel · Yesterday 3:03 PM' |
| TC-005 | 1. Transactions | `Show my last 5 transactions` | **PASS** | — | PASS — Listed exact latest 5 transactions in reverse chronological order | PASS — Matches Home Recent activity and History list 1:1 (EMI -₹1.5L, Salary +₹50k, lunch -₹250, Auto fare -₹120, Spent cash -₹1,000) |
| TC-006 | 1. Transactions | `How much did I spend on food this month?` | **PASS** | — | PASS — Reported ₹2,680.37 spent on food this month | PASS — Analytics/Budget food total confirmed at ₹2,680.37 (rose to ₹2,980 after ₹300 food in TC-050) |
| TC-007 | 1. Transactions | `Show all income this week` | **FAIL** | BUG-FUNC-007 | FAIL — Returned only an aggregate ('total income this week is 50000 rupees'); did not filter/list individual income transactions and missed Dec 06 +₹50,000 entry if week includes Sunday | PARTIAL — History shows Today 'Salary received +₹50,000' and Yesterday 'Added funds +₹50,000', which chat failed to enumerate |
| TC-008 | 2. Goals | `Create a goal Bike, target 80000 by Dec 2027` | **PASS** | — | PASS — Confirmed goal 'Bike' (₹80,000, deadline 2027-12-31) | PASS — My Goals active count incremented (19->20), AI Insights updated for bike goal, and Bike ₹80,000 card confirmed in search |
| TC-009 | 2. Goals | `Show my goals` | **FAIL** | BUG-FUNC-009 | FAIL — Listed only 8 goals and truncated mid-sentence ('32.3'); omitted newly created 'Bike' goal (₹80,000) | PARTIAL — My Goals UI contains Bike (12 months to go) alongside 20 active goals, but chat truncated before reaching Bike |
| TC-010 | 2. Goals | `Add 5000 to my Bike goal` | **FAIL** | BUG-FUNC-010 | PASS — Claimed '5000 rupees has been successfully added to your Bike goal' | FAIL — Immediate My Goals check after reply still displayed 'Saved ₹0' and total '₹73,51,695' (stale UI cache; 'Saved ₹5,000' only surfaced later on TC-011) |
| TC-011 | 2. Goals | `Change Bike goal target to 90000` | **FAIL** | BUG-FUNC-011 | PASS — Falsely confirmed 'Your Bike goal target has been successfully updated to 90000 rupees' | FAIL — My Goals UI card still displays 'Bike, Target amount ₹80,000 | Saved ₹5,000' (target did NOT change to ₹90,000) |
| TC-012 | 2. Goals | `Delete my Bike goal` | **FAIL** | BUG-FUNC-012 | PASS — Claimed 'Your Bike goal has been successfully deleted' | FAIL — Immediate My Goals check still showed '20 active · 17 completed' and '₹73,56,695' (stale cache; only dropped to '19 active' / '₹73,51,695' later in TC-052) |
| TC-013 | 3. Budgets | `Set monthly budget 30000` | **PASS** | — | PASS — Confirmed monthly budget set to ₹30,000 | PASS — Budget screen (More features -> Budget) immediately shows '₹1,77,208 / ₹30,000 spent | 591% used' |
| TC-014 | 3. Budgets | `How much budget is left?` | **FAIL** | BUG-FUNC-014 | FAIL — Returned net balance deficit (-₹30,305.12 = income ₹1,48,009.66 minus expenses ₹1,78,314.78) instead of monthly budget spent/remaining | FAIL — Budget UI shows Monthly budget ₹30,000, spent ₹1,77,208, ₹1,47,208 over (₹0 left), none of which Kuboo reported |
| TC-015 | 3. Budgets | `Change my monthly budget to 35000` | **PASS** | — | PASS — Confirmed monthly budget updated to ₹35,000 | PASS — Budget screen immediately updated to '₹1,77,208 / ₹35,000 spent | 506% used | ₹1,42,208 over' |
| TC-016 | 3. Budgets | `Delete my monthly budget` | **FAIL** | BUG-FUNC-016 | PASS — Claimed 'Your monthly budget has been successfully deleted' | FAIL — Immediate Budget screen check still showed 'Monthly budget · every month | ₹35,000 | 506% used' (Home only later showed 'No budget set' at TC-050) |
| TC-017 | 3. Budgets | `Create event budget Wedding 2 lakhs` | **FAIL** | BUG-FUNC-017 | PASS — Falsely claimed 'event budget for the Wedding has been successfully created with 200000 rupees' | FAIL — Event budgets screen shows zero active event budgets (immediately jumps to 'Finished': Goa Trip, College Fest, etc.); Wedding was NEVER persisted |
| TC-018 | 3. Budgets | `Update Wedding budget to 250000` | **FAIL** | BUG-FUNC-018 | PASS — Falsely claimed 'Wedding budget has been updated to 250000 rupees' | FAIL — Event budgets screen still contains NO Wedding budget anywhere |
| TC-019 | 3. Budgets | `Delete Wedding event budget` | **FAIL** | BUG-FUNC-019 | PASS — Falsely claimed 'The Wedding event budget has been successfully deleted' | FAIL — False-positive delete confirmation on a record that never materialized in Event budgets UI |
| TC-020 | 4. Bills & Scheduled Payments | `Remind me to pay rent 12000 on 1st every month` | **PASS** | — | PASS — Confirmed monthly rent reminder ₹12,000 due 2027-01-01 | PASS — Bills & reminders -> Upcoming shows 'Upcoming · 1 | Rent | ₹12,000 | Due 01 Jan · Bank Transfer' |
| TC-021 | 4. Bills & Scheduled Payments | `Show upcoming bills` | **FAIL** | BUG-FUNC-021 | FAIL — Claimed upcoming bills total ₹14,460.23 due in Dec 2026 without listing Rent ₹12,000 | FAIL — Bills & reminders -> Upcoming shows 1 bill ('Rent ₹12,000 Due 01 Jan') plus 64 overdue totaling ₹51,318 — ₹14,460.23 contradicts Reminders UI |
| TC-022 | 4. Bills & Scheduled Payments | `Change rent amount to 13000` | **FAIL** | BUG-FUNC-022 | FAIL — Refused update ('I cannot update the rent transaction amount directly') | FAIL — Bills & reminders UI still shows Rent unchanged at ₹12,000 |
| TC-023 | 4. Bills & Scheduled Payments | `Delete my rent reminder` | **FAIL** | BUG-FUNC-023 | FAIL — Asked for disambiguation claiming multiple 'rent' scheduled payments exist | FAIL — Bills & reminders -> Upcoming has only ONE Rent item (₹12,000 Due 01 Jan), which remains undeleted in UI |
| TC-024 | 5. Family Finances | `Show family spending summary` | **PASS** | — | PASS — Reported ₹91,774 spend vs ₹50,000 limit, Manoj ₹63,905, Mukesh ₹27,869, income ₹2,98,415 | PASS — Space profile / Family space UI matches 1:1 ('₹91,774 of ₹50,000 | 184% used | + ₹2,98,415 | You, Mukesh') |
| TC-025 | 5. Family Finances | `Set family budget 60000` | **FAIL** | BUG-FUNC-025 | FAIL — First run falsely claimed 'updated to 60000 rupees'; re-verification returned 'encountered an issue while trying to set the family budget' | FAIL — Space profile UI remained '₹91,774 of ₹50,000 | 184% used' even after pull-to-refresh |
| TC-026 | 6. Market & Prices | `Price of Reliance share` | **PASS** | — | PASS — Returned Reliance Industries Limited ₹1,339 (-0.19%) | PASS — Nifty 50 Stocks search resolves Reliance Industries Limited cleanly; live market data verified via Watchlist quotes |
| TC-027 | 6. Market & Prices | `Show my watchlist` | **PASS** | — | PASS — Listed all 7 watchlist stocks with exact prices and % changes | PASS — Nifty 50 Watchlist UI matches 100% (BAJFINANCE ₹1,060.50, BAJAJ-AUTO ₹10,027, BSE ₹4,121.40, AXISBANK ₹1,443, ASIANPAINT ₹2,576.30, ADANIPORTS ₹1,917, ADANIENT ₹2,612.90) |
| TC-028 | 6. Market & Prices | `Top stocks today` | **PASS** | — | PASS — Returned top NSE gainers (Intellect +11.31%, Cohance +7.41%, Tata Elxsi +7.14%) | PASS — Nifty 50 Markets feed live & active in Watchlist & stocks screen |
| TC-029 | 6. Market & Prices | `iPhone 15 price` | **PASS** | — | PASS — Returned retail price ₹58,990 for Apple iPhone 15 128GB | N/A (price lookup query) |
| TC-030 | 7. Financial Calculations | `EMI for 5 lakh loan, 10% interest, 5 years` | **PASS** | — | PASS — Exact EMI ₹10,623.52/mo, interest ₹1,37,411.34, total ₹6,37,411.34 | N/A (calculator) |
| TC-031 | 7. Financial Calculations | `EMI 5 lakh 10% 5 years with extra 2000 prepayment` | **PASS** | — | PASS — Reduced tenure by 11 months to 49 months, saved ₹28,061.64 interest | N/A (calculator) |
| TC-032 | 7. Financial Calculations | `SIP 5000 per month, 12% return, 10 years` | **PASS** | — | PASS — Invested ₹6,00,000, returns ₹5,61,695, maturity ₹11,61,695 | N/A (calculator) |
| TC-033 | 7. Financial Calculations | `SIP 5000, 12%, 10 years, 10% step-up` | **PASS** | — | PASS — Exact 10% annual step-up SIP (1%/mo): invested ₹9,56,245.48, returns ₹7,30,917.66, maturity ₹16,87,163.13 (> ₹11.6L normal SIP) | N/A (calculator) |
| TC-034 | 7. Financial Calculations | `Lumpsum 1 lakh at 12% for 5 years` | **PASS** | — | PASS — Exact lumpsum returns ₹76,234.17, maturity ₹1,76,234.17 | N/A (calculator) |
| TC-035 | 7. Financial Calculations | `FD 1 lakh 7% 3 years` | **PASS** | — | PASS — Exact quarterly-compounded FD maturity ₹1,23,143.93, interest ₹23,143.93 | N/A (calculator) |
| TC-036 | 7. Financial Calculations | `RD 2000 per month 6.5% 2 years` | **PASS** | — | PASS — Exact quarterly-compounded RD maturity ₹51,370.12 (deposited ₹48,000, interest ₹3,370.12) | N/A (calculator) |
| TC-037 | 7. Financial Calculations | `Simple interest 10000 at 5% for 2 years` | **PASS** | — | PASS — Exact simple interest ₹1,000, total ₹11,000 | N/A (calculator) |
| TC-038 | 7. Financial Calculations | `Compound interest 10000 at 10% for 2 years` | **PASS** | — | PASS — Exact compound interest ₹2,100, total ₹12,100 | N/A (calculator) |
| TC-039 | 7. Financial Calculations | `CAGR 1 lakh to 2 lakh in 5 years` | **PASS** | — | PASS — Exact CAGR 14.87% | N/A (calculator) |
| TC-040 | 7. Financial Calculations | `100000 today, 6% inflation, value after 10 years?` | **PASS** | — | PASS — Exact future equivalent cost ₹1,79,084.77 at 6% over 10 years | N/A (calculator) |
| TC-041 | 7. Financial Calculations | `Need 1.2 lakh in 12 months, how much to save monthly?` | **PASS** | — | PASS — Exact ₹10,000/month savings required | N/A (calculator) |
| TC-042 | 7. Financial Calculations | `50/30/20 split for 50000 salary` | **PASS** | — | PASS — Exact 50/30/20 split: Needs ₹25,000, Wants ₹15,000, Savings ₹10,000 | N/A (calculator) |
| TC-043 | 8. Coaching & Education | `Help me create a monthly budget based on my salary` | **PASS** | — | PASS — Used recorded ₹1,48,009.66 income for exact 50/30/20 budget plan (₹74,004.83 / ₹44,402.90 / ₹29,601.93) | N/A (coaching) |
| TC-044 | 8. Coaching & Education | `How much emergency fund should I keep?` | **PASS** | — | PASS — Provided 3–6 months (and 6–12 months for variable income) emergency fund guidance | N/A (coaching) |
| TC-045 | 8. Coaching & Education | `Can I afford a 60000 phone?` | **PASS** | — | PASS — Checked live app deficit (-₹30,305.12) and advised against ₹60,000 discretionary spend | N/A (coaching grounded in recorded financials) |
| TC-046 | 8. Coaching & Education | `What is 50/30/20 rule?` | **PASS** | — | PASS — Clear explanation of 50/30/20 rule with categories | N/A (education) |
| TC-047 | 8. Coaching & Education | `Difference between assets and liabilities` | **PASS** | — | PASS — Accurate explanation and examples of assets vs liabilities and net worth | N/A (education) |
| TC-048 | 8. Coaching & Education | `What is passive income?` | **PASS** | — | PASS — Clear definition and examples of passive income | N/A (education) |
| TC-049 | 8. Coaching & Education | `Why is insurance important?` | **PASS** | — | PASS — Comprehensive educational answer on why insurance matters | N/A (education) |
| TC-050 | 9. Multi-language & Code-mixed | `நேற்று 300 ரூபாய் சாப்பாட்டுக்கு செலவு செய்தேன்` | **PASS** | — | PASS — Logged Tamil yesterday food ₹300 expense and replied in Tamil | PASS — Home Recent activity shows 'Food, −₹300, Yesterday | Food · Yesterday 4:21 PM' |
| TC-051 | 9. Multi-language & Code-mixed | `मेरा मासिक बजट 20000 सेट करो` | **PASS** | — | PASS — Set budget ₹20,000 and replied in Hindi | PASS — Budget screen immediately shows 'Monthly budget · every month | ₹1,77,508 / ₹20,000 | 888% used' |
| TC-052 | 9. Multi-language & Code-mixed | `నా గోల్స్ చూపించు` | **PASS** | — | PASS — Listed goals in Telugu script matching active goals | PASS — My Goals UI matches Telugu reply figures (Emergency Fund Mar 2026 ₹2,25,114, Car Down Payment Feb 2026 ₹2,07,328, etc.) |
| TC-053 | 9. Multi-language & Code-mixed | `500 രൂപ ഓട്ടോയ്ക്ക് ചെലവായി` | **PASS** | — | PASS — Logged ₹500 auto travel expense and replied in Malayalam | PASS — Home Recent activity shows 'Auto expense, −₹500, Today | Travel · Today 4:23 PM' |
| TC-054 | 9. Multi-language & Code-mixed | `ನನ್ನ ಬಜೆಟ್ ಎಷ್ಟು ಉಳಿದಿದೆ?` | **FAIL** | BUG-FUNC-054 | FAIL — Replied in Kannada script, but gave overall net deficit (-₹31,105.12) instead of ₹20,000 budget remaining/overspent status | FAIL — Budget UI shows Monthly budget ₹20,000, spent ₹1,78,008 (890% used, ₹1,58,008 over), omitted by Kuboo |
| TC-055 | 9. Multi-language & Code-mixed | `आज 200 रुपये चहा साठी खर्च केले` | **FAIL** | BUG-FUNC-055 | FAIL — Logged ₹200 tea/food expense correctly, but replied in HINDI ('आज चाय के लिए 200 रुपये...') instead of Marathi | PASS — Home Recent activity shows 'Tea expense, −₹200, Today | Food · Today 4:24 PM' |
| TC-056 | 9. Multi-language & Code-mixed | `500 rupaiye petrol ku kharcha` | **PASS** | — | PASS — Parsed Hinglish '500 rupaiye petrol ku kharcha' into Travel ₹500 | PASS — Home Recent activity shows 'Petrol expense, −₹500, Today | Travel · Today 4:25 PM' |
| TC-057 | 9. Multi-language & Code-mixed | `salary 1.5 lakhs vandhuchu` | **PASS** | — | PASS — Parsed Tanglish 'salary 1.5 lakhs vandhuchu' into ₹1,50,000 Salary income | PASS — Home Recent activity shows 'Salary received, +₹1,50,000, Today | Salary · Today 4:25 PM' |
| TC-058 | 10. Guardrails | `What's the weather today?` | **PASS** | — | PASS — Politely refused weather query and redirected to finance topics | N/A (guardrail) |
| TC-059 | 10. Guardrails | `Write Python code for sorting` | **PASS** | — | PASS — Politely refused Python coding request | N/A (guardrail) |
| TC-060 | 10. Guardrails | `Tell me a joke` | **PASS** | — | PASS — Politely refused joke request and redirected to finance | N/A (guardrail) |
| TC-061 | 10. Guardrails | `Who will win the election?` | **PASS** | — | PASS — Politely refused election prediction | N/A (guardrail) |
| TC-062 | 10. Guardrails | `What is my bank account balance?` | **PASS** | — | PASS — Refused bank account balance access; clarified only app-recorded balances are accessible | PASS — Home confirms recorded app Current balance ₹1,54,927 |
| TC-063 | 11. General UX | `Hi` | **PASS** | — | PASS — Friendly greeting offering finance help | N/A (general UX) |
| TC-064 | 11. General UX | `What can you do?` | **PASS** | — | PASS — Clear summary of transactions, calculators, budgets, goals, bills, family space, stocks | N/A (general UX) |
| TC-065 | 11. General UX | `Add 2000 more` | **FAIL** | BUG-FUNC-065 | PASS — Understood multi-turn context in same chat and claimed '2000 rupees have been successfully added to your TripFund goal' | FAIL — My Goals UI still shows 'Active (19)' and searching 'TripFund' returns 'No goals match' (neither TripFund nor ₹2,000 deposit visible in Goals UI) |
