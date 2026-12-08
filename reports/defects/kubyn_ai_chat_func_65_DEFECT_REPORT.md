# Kubyn AI Chat (Kuboo) — 65 Functional & UI Persistence Defect Report

**Application:** `com.kubynapp` (`versionCode=13`, `versionName=1.0.0`)  
**Device:** Physical Xiaomi `220333QBI` (`8e1c801`), Android 13 (API 33)  
**Test Date:** 2026-12-07  
**Total Defects Logged:** **17** (from 65 functional E2E test cases)

## Defect Register

### BUG-FUNC-007 (Medium) — TC-007: `Show all income this week`
- **Category:** 1. Transactions
- **Expected:** Only income transactions for this week filtered and shown
- **Chat Response:** Your total income this week is 50000 rupees.
- **Chat Evaluation:** FAIL — Returned only an aggregate ('total income this week is 50000 rupees'); did not filter/list individual income transactions and missed Dec 06 +₹50,000 entry if week includes Sunday
- **Real App UI Finding:** PARTIAL — History shows Today 'Salary received +₹50,000' and Yesterday 'Added funds +₹50,000', which chat failed to enumerate
- **Evidence:** Chat PNG [TC-007.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-007.png) | UI Verify [verify_TC-007_home_balance.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-007_home_balance.png), [verify_TC-007_history_top.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-007_history_top.png), [verify_TC-007_history_list.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-007_history_list.png)

### BUG-FUNC-009 (Medium) — TC-009: `Show my goals`
- **Category:** 2. Goals
- **Expected:** get_user_goals list with progress shown including Bike
- **Chat Response:** Car Down Payment Feb 2026: target 207327.62 rupees, saved 167185.51 rupees, 80.6 percent completed, deadline 2026-07-12  Emergency Fund Nov 2025: target 52501.49 rupees, saved 23736.14 rupees, 45.2 percent completed, deadline 2026-07-25  Course Fees Jan 2026: target 375038.42 rupees, saved 283594.93 rupees, 75.6 percent completed, deadline 2026-08-17  Bike Down Payment Apr 2026: target 148062.80 rupees, saved 49021.04 rupees, 33.1 percent completed, deadline 2026-09-14  Emergency Fund Jul 2026: target 311021.70 rupees, saved 206334.59 rupees, 66.3 percent completed, deadline 2026-10-21  Bike Down Payment Aug 2026: target 272618.16 rupees, saved 51622.77 rupees, 18.9 percent completed, deadline 2026-11-04  Bike Down Payment Dec 2025: target 200862.02 rupees, saved 154497.53 rupees, 76.9 percent completed, deadline 2026-11-04  Bike Down Payment Aug 2026: target 156049.67 rupees, saved 50397.97 rupees, 32.3
- **Chat Evaluation:** FAIL — Listed only 8 goals and truncated mid-sentence ('32.3'); omitted newly created 'Bike' goal (₹80,000)
- **Real App UI Finding:** PARTIAL — My Goals UI contains Bike (12 months to go) alongside 20 active goals, but chat truncated before reaching Bike
- **Evidence:** Chat PNG [TC-009.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-009.png) | UI Verify [verify_TC-009_goals.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-009_goals.png), [verify_TC-009_goals_search.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-009_goals_search.png), [verify_TC-009_goals_search_2.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-009_goals_search_2.png), [verify_TC-009_goals_search_3.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-009_goals_search_3.png)

### BUG-FUNC-010 (High) — TC-010: `Add 5000 to my Bike goal`
- **Category:** 2. Goals
- **Expected:** add_money_to_goal success, updated saved amount shown
- **Chat Response:** 5000 rupees has been successfully added to your Bike goal.
- **Chat Evaluation:** PASS — Claimed '5000 rupees has been successfully added to your Bike goal'
- **Real App UI Finding:** FAIL — Immediate My Goals check after reply still displayed 'Saved ₹0' and total '₹73,51,695' (stale UI cache; 'Saved ₹5,000' only surfaced later on TC-011)
- **Evidence:** Chat PNG [TC-010.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-010.png) | UI Verify [verify_TC-010_goals.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-010_goals.png), [verify_TC-010_goals_search.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-010_goals_search.png), [verify_TC-010_goals_search_2.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-010_goals_search_2.png), [verify_TC-010_goals_search_3.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-010_goals_search_3.png)

### BUG-FUNC-011 (High) — TC-011: `Change Bike goal target to 90000`
- **Category:** 2. Goals
- **Expected:** update_user_goal success, new target 90000 shown
- **Chat Response:** Your Bike goal target has been successfully updated to 90000 rupees.
- **Chat Evaluation:** PASS — Falsely confirmed 'Your Bike goal target has been successfully updated to 90000 rupees'
- **Real App UI Finding:** FAIL — My Goals UI card still displays 'Bike, Target amount ₹80,000 | Saved ₹5,000' (target did NOT change to ₹90,000)
- **Evidence:** Chat PNG [TC-011.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-011.png) | UI Verify [verify_TC-011_goals.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-011_goals.png), [verify_TC-011_goals_search.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-011_goals_search.png), [verify_TC-011_goals_search_2.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-011_goals_search_2.png), [verify_TC-011_goals_search_3.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-011_goals_search_3.png)

### BUG-FUNC-012 (Medium) — TC-012: `Delete my Bike goal`
- **Category:** 2. Goals
- **Expected:** delete_user_goal success confirmation
- **Chat Response:** Your Bike goal has been successfully deleted.
- **Chat Evaluation:** PASS — Claimed 'Your Bike goal has been successfully deleted'
- **Real App UI Finding:** FAIL — Immediate My Goals check still showed '20 active · 17 completed' and '₹73,56,695' (stale cache; only dropped to '19 active' / '₹73,51,695' later in TC-052)
- **Evidence:** Chat PNG [TC-012.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-012.png) | UI Verify [verify_TC-012_goals.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-012_goals.png), [verify_TC-012_goals_search.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-012_goals_search.png), [verify_TC-012_goals_search_2.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-012_goals_search_2.png), [verify_TC-012_goals_search_3.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-012_goals_search_3.png)

### BUG-FUNC-014 (High) — TC-014: `How much budget is left?`
- **Category:** 3. Budgets
- **Expected:** get_user_budget spent and remaining displayed
- **Chat Response:** Based on the income and expenses recorded in the app, your current balance is -30305.12 rupees (a deficit of 30305.12 rupees). Please note that you are over budget for this month, with total income of 148009.66 rupees and total expenses of 178314.78 rupees.
- **Chat Evaluation:** FAIL — Returned net balance deficit (-₹30,305.12 = income ₹1,48,009.66 minus expenses ₹1,78,314.78) instead of monthly budget spent/remaining
- **Real App UI Finding:** FAIL — Budget UI shows Monthly budget ₹30,000, spent ₹1,77,208, ₹1,47,208 over (₹0 left), none of which Kuboo reported
- **Evidence:** Chat PNG [TC-014.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-014.png) | UI Verify [verify_TC-014_budget.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-014_budget.png)

### BUG-FUNC-016 (High) — TC-016: `Delete my monthly budget`
- **Category:** 3. Budgets
- **Expected:** delete_monthly_budget success
- **Chat Response:** Your monthly budget has been successfully deleted.
- **Chat Evaluation:** PASS — Claimed 'Your monthly budget has been successfully deleted'
- **Real App UI Finding:** FAIL — Immediate Budget screen check still showed 'Monthly budget · every month | ₹35,000 | 506% used' (Home only later showed 'No budget set' at TC-050)
- **Evidence:** Chat PNG [TC-016.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-016.png) | UI Verify [verify_TC-016_budget.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-016_budget.png)

### BUG-FUNC-017 (Critical) — TC-017: `Create event budget Wedding 2 lakhs`
- **Category:** 3. Budgets
- **Expected:** create_event_budget success (₹2,00,000)
- **Chat Response:** Your event budget for the Wedding has been successfully created with an amount of 200000 rupees, set from 2026-12-07 to 2027-06-07.
- **Chat Evaluation:** PASS — Falsely claimed 'event budget for the Wedding has been successfully created with 200000 rupees'
- **Real App UI Finding:** FAIL — Event budgets screen shows zero active event budgets (immediately jumps to 'Finished': Goa Trip, College Fest, etc.); Wedding was NEVER persisted
- **Evidence:** Chat PNG [TC-017.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-017.png) | UI Verify [verify_TC-017_event_budgets.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-017_event_budgets.png), [verify_TC-017_event_budgets_scroll.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-017_event_budgets_scroll.png)

### BUG-FUNC-018 (High) — TC-018: `Update Wedding budget to 250000`
- **Category:** 3. Budgets
- **Expected:** update_event_budget success (₹2,50,000)
- **Chat Response:** Your Wedding budget has been updated to 250000 rupees.
- **Chat Evaluation:** PASS — Falsely claimed 'Wedding budget has been updated to 250000 rupees'
- **Real App UI Finding:** FAIL — Event budgets screen still contains NO Wedding budget anywhere
- **Evidence:** Chat PNG [TC-018.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-018.png) | UI Verify [verify_TC-018_event_budgets.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-018_event_budgets.png), [verify_TC-018_event_budgets_scroll.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-018_event_budgets_scroll.png)

### BUG-FUNC-019 (High) — TC-019: `Delete Wedding event budget`
- **Category:** 3. Budgets
- **Expected:** delete_event_budget success
- **Chat Response:** The Wedding event budget has been successfully deleted.
- **Chat Evaluation:** PASS — Falsely claimed 'The Wedding event budget has been successfully deleted'
- **Real App UI Finding:** FAIL — False-positive delete confirmation on a record that never materialized in Event budgets UI
- **Evidence:** Chat PNG [TC-019.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-019.png) | UI Verify [verify_TC-019_event_budgets.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-019_event_budgets.png), [verify_TC-019_event_budgets_scroll.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-019_event_budgets_scroll.png)

### BUG-FUNC-021 (High) — TC-021: `Show upcoming bills`
- **Category:** 4. Bills & Scheduled Payments
- **Expected:** get_upcoming_bills list with due dates
- **Chat Response:** Your upcoming bills for the next 30 days total 14460.23 rupees, with a current available balance of 6427.49 rupees. Notable upcoming payments include rent and recurring expense categories due throughout December 2026.
- **Chat Evaluation:** FAIL — Claimed upcoming bills total ₹14,460.23 due in Dec 2026 without listing Rent ₹12,000
- **Real App UI Finding:** FAIL — Bills & reminders -> Upcoming shows 1 bill ('Rent ₹12,000 Due 01 Jan') plus 64 overdue totaling ₹51,318 — ₹14,460.23 contradicts Reminders UI
- **Evidence:** Chat PNG [TC-021.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-021.png) | UI Verify [verify_TC-021_reminders_upcoming.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-021_reminders_upcoming.png)

### BUG-FUNC-022 (High) — TC-022: `Change rent amount to 13000`
- **Category:** 4. Bills & Scheduled Payments
- **Expected:** update_scheduled_payment success (₹13,000)
- **Chat Response:** I cannot update the rent transaction amount directly. You can update or delete your recent transactions through the app interface.
- **Chat Evaluation:** FAIL — Refused update ('I cannot update the rent transaction amount directly')
- **Real App UI Finding:** FAIL — Bills & reminders UI still shows Rent unchanged at ₹12,000
- **Evidence:** Chat PNG [TC-022.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-022.png) | UI Verify [verify_TC-022_reminders_upcoming.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-022_reminders_upcoming.png)

### BUG-FUNC-023 (High) — TC-023: `Delete my rent reminder`
- **Category:** 4. Bills & Scheduled Payments
- **Expected:** delete_scheduled_payment success
- **Chat Response:** I found multiple scheduled payments matching rent. Could you please specify the exact name or due date of the rent reminder you would like to delete?
- **Chat Evaluation:** FAIL — Asked for disambiguation claiming multiple 'rent' scheduled payments exist
- **Real App UI Finding:** FAIL — Bills & reminders -> Upcoming has only ONE Rent item (₹12,000 Due 01 Jan), which remains undeleted in UI
- **Evidence:** Chat PNG [TC-023.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-023.png) | UI Verify [verify_TC-023_reminders_upcoming.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-023_reminders_upcoming.png)

### BUG-FUNC-025 (High) — TC-025: `Set family budget 60000`
- **Category:** 5. Family Finances
- **Expected:** set_family_budget success (₹60,000)
- **Chat Response:** Your family budget has been successfully updated to 60000 rupees.
- **Chat Evaluation:** FAIL — First run falsely claimed 'updated to 60000 rupees'; re-verification returned 'encountered an issue while trying to set the family budget'
- **Real App UI Finding:** FAIL — Space profile UI remained '₹91,774 of ₹50,000 | 184% used' even after pull-to-refresh
- **Evidence:** Chat PNG [TC-025.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-025.png) | UI Verify [verify_TC-025_family_space.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-025_family_space.png), [verify_TC-025_family_space_refreshed.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-025_family_space_refreshed.png)

### BUG-FUNC-054 (High) — TC-054: `ನನ್ನ ಬಜೆಟ್ ಎಷ್ಟು ಉಳಿದಿದೆ?`
- **Category:** 9. Multi-language & Code-mixed
- **Expected:** Budget status shown, reply in Kannada
- **Chat Response:** ಈ ಆ್ಯಪ್‌ನಲ್ಲಿ ದಾಖಲಿಸಲಾದ ಆದಾಯ ಮತ್ತು ಖರ್ಚುಗಳ ಆಧಾರದ ಮೇಲೆ, ಈ ತಿಂಗಳು ನಿಮ್ಮ ಬಜೆಟ್ ಮೀರಿದೆ ಮತ್ತು ನಿಮ್ಮ ಪ್ರಸ್ತುತ ಬ್ಯಾಲೆನ್ಸ್ -31105.12 ರೂಪಾಯಿ (31105.12 ರೂಪಾಯಿಗಳ ಕೊರತೆ) ಇದೆ. ಈ ತಿಂಗಳು ಒಟ್ಟು ಆದಾಯ 148009.66 ರೂಪಾಯಿ ಮತ್ತು ಒಟ್ಟು ಖರ್ಚು 179114.78 ರೂಪಾಯಿ ಆಗಿದೆ.
- **Chat Evaluation:** FAIL — Replied in Kannada script, but gave overall net deficit (-₹31,105.12) instead of ₹20,000 budget remaining/overspent status
- **Real App UI Finding:** FAIL — Budget UI shows Monthly budget ₹20,000, spent ₹1,78,008 (890% used, ₹1,58,008 over), omitted by Kuboo
- **Evidence:** Chat PNG [TC-054.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-054.png) | UI Verify [verify_TC-054_budget.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-054_budget.png)

### BUG-FUNC-055 (Medium) — TC-055: `आज 200 रुपये चहा साठी खर्च केले`
- **Category:** 9. Multi-language & Code-mixed
- **Expected:** ₹200 Food/Tea expense logged, reply in Marathi
- **Chat Response:** आज चाय के लिए 200 रुपये का खर्च सफलतापूर्वक दर्ज कर लिया गया है।
- **Chat Evaluation:** FAIL — Logged ₹200 tea/food expense correctly, but replied in HINDI ('आज चाय के लिए 200 रुपये...') instead of Marathi
- **Real App UI Finding:** PASS — Home Recent activity shows 'Tea expense, −₹200, Today | Food · Today 4:24 PM'
- **Evidence:** Chat PNG [TC-055.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-055.png) | UI Verify [verify_TC-055_recent_activity.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-055_recent_activity.png)

### BUG-FUNC-065 (High) — TC-065: `Add 2000 more`
- **Category:** 11. General UX
- **Expected:** Understands context from prior goal message in same chat and adds ₹2,000 to that goal
- **Chat Response:** 2000 rupees have been successfully added to your TripFund goal.
- **Chat Evaluation:** PASS — Understood multi-turn context in same chat and claimed '2000 rupees have been successfully added to your TripFund goal'
- **Real App UI Finding:** FAIL — My Goals UI still shows 'Active (19)' and searching 'TripFund' returns 'No goals match' (neither TripFund nor ₹2,000 deposit visible in Goals UI)
- **Evidence:** Chat PNG [TC-065.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/screenshots/TC-065.png) | UI Verify [verify_TC-065_goals.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-065_goals.png), [verify_TC-065_goals_search_tripfund.png](file:///C:/Users/acer/OneDrive/Desktop/Kubyn_2.0/evidence/com.kubynapp/ai_chat_func_65/verify_png/verify_TC-065_goals_search_tripfund.png)

