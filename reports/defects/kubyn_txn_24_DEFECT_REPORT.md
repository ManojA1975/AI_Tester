# Kubyn Transactions (Add & List) — Defect Report

Total Defects Logged: **6**

## BUG-TXN-P02: TXN-P-02 — Add income (P1)
- **Module:** Add
- **Actual Behavior:** Added ₹30,000 Salary income (saved=True); Home Income updated ₹48,009 -> ₹48,009.
- **Expected Behavior:** Saved, income total rises
- **Evidence:** `evidence/com.kubynapp/txn_24/screenshots/TXN-P-02.png`, `evidence/com.kubynapp/txn_24/xml/TXN-P-02.xml`

## BUG-TXN-P03: TXN-P-03 — Large expense alert at 20,000 (P0)
- **Module:** Add
- **Actual Behavior:** Saved ₹20,000 expense, but NO high-priority large-expense alert appeared in app UI or Android notification shade.
- **Expected Behavior:** High-priority alert shown in app or push
- **Evidence:** `evidence/com.kubynapp/txn_24/screenshots/TXN-P-03.png`, `evidence/com.kubynapp/txn_24/xml/TXN-P-03.xml`

## BUG-TXN-P08: TXN-P-08 — Filter and search (P1)
- **Module:** List
- **Actual Behavior:** Date filter chips (All Time/Today/This Week/Last Week) and Type tabs (All/Income/Expense) filter entries properly, but Category filter and Search box are missing on History.
- **Expected Behavior:** Only matching entries shown
- **Evidence:** `evidence/com.kubynapp/txn_24/screenshots/TXN-P-08.png`, `evidence/com.kubynapp/txn_24/xml/TXN-P-08.xml`

## TXN-P-10: TXN-P-10 — Delete transaction (P1)
- **Module:** List
- **Actual Behavior:** Deleted 1 QA transaction(s); Home recalculated Expenses ₹21,944 -> ₹21,969, Balance -> ₹62,772.
- **Expected Behavior:** Removed, totals recalculate
- **Evidence:** `evidence/com.kubynapp/txn_24/screenshots/TXN-P-10.png`, `evidence/com.kubynapp/txn_24/xml/TXN-P-10.xml`

## BUG-TXN-P11: TXN-P-11 — List header shows financials and message (P1)
- **Module:** List
- **Actual Behavior:** History header shows exact financial totals (Balance ₹62,797 + .49 paise), but NO status/cloud message is displayed on History screen (has_cloud_msg=False).
- **Expected Behavior:** Totals and cloud message shown and consistent with home
- **Evidence:** `evidence/com.kubynapp/txn_24/screenshots/TXN-P-11.png`, `evidence/com.kubynapp/txn_24/xml/TXN-P-11.xml`

## BUG-TXN-N12: TXN-N-12 — Delete during sync (P1)
- **Module:** List
- **Actual Behavior:** Offline delete behavior anomaly: saved_off=False, deleted_offline=0, ghosts_after_sync=0.
- **Expected Behavior:** Consistent final state, no ghost item
- **Evidence:** `evidence/com.kubynapp/txn_24/screenshots/TXN-N-12.png`, `evidence/com.kubynapp/txn_24/xml/TXN-N-12.xml`
