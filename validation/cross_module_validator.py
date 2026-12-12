# -*- coding: utf-8 -*-
"""
validation/cross_module_validator.py
Bidirectional cross-module state reconciliation engine verifying the Golden Rule:
AI Chat / API mutations must match live UI screens (Dashboard, History, Goals, Budgets)
and DB ledgers without stale cache, wrong-entity, ghost-mutation, or aggregate drift.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence

from .calculation_validator import CalculationValidator


@dataclass
class CrossModuleDiscrepancy:
    discrepancy_type: str  # state_mismatch, stale_data, wrong_entity, aggregate_drift, deleted_still_visible
    severity: str
    entity_key: str
    source_a: str
    source_b: str
    details: str


class CrossModuleValidator:
    """Reconciles entity snapshots and totals across Chat, UI Screens, API, and Database."""

    @staticmethod
    def reconcile_entity_mutation(
        entity_name: str,
        before_ui: Dict[str, Any],
        after_ui: Dict[str, Any],
        claimed_by_chat: Dict[str, Any],
        sibling_before: Optional[Dict[str, Any]] = None,
        sibling_after: Optional[Dict[str, Any]] = None,
        expected_fields: Sequence[str] = ("amount", "target", "saved", "limit"),
    ) -> List[CrossModuleDiscrepancy]:
        """
        Detects:
        - state_mismatch: Chat claimed success while UI entity stayed unchanged.
        - stale_data: UI updated field, Chat still quotes old value.
        - wrong_entity: Target unchanged while unrelated sibling mutated.
        """
        issues: List[CrossModuleDiscrepancy] = []

        # 1. Did chat claim a value that UI actually reflects?
        for field_name in expected_fields:
            if field_name in claimed_by_chat and field_name in after_ui:
                c_val = str(claimed_by_chat[field_name]).strip()
                u_val = str(after_ui[field_name]).strip()
                b_val = str(before_ui.get(field_name, "")).strip()
                if c_val != u_val:
                    dtype = "stale_data" if (b_val != u_val and c_val == b_val) else "state_mismatch"
                    issues.append(CrossModuleDiscrepancy(
                        discrepancy_type=dtype,
                        severity="CRITICAL",
                        entity_key=entity_name,
                        source_a="AI_Chat",
                        source_b="App_UI",
                        details=f"Field '{field_name}' on '{entity_name}': Chat='{c_val}' vs UI='{u_val}' (before='{b_val}').",
                    ))

        # 2. Deleted record reappearance / failed deletion
        if claimed_by_chat.get("deleted") is True and after_ui.get("exists", True):
            issues.append(CrossModuleDiscrepancy(
                discrepancy_type="deleted_still_visible",
                severity="CRITICAL",
                entity_key=entity_name,
                source_a="AI_Chat",
                source_b="App_UI",
                details=f"Chat confirmed deleting '{entity_name}', but entity still exists in UI.",
            ))

        # 3. Wrong-entity side effect check
        if sibling_before is not None and sibling_after is not None:
            for s_key, s_prev in sibling_before.items():
                if sibling_after.get(s_key) != s_prev:
                    issues.append(CrossModuleDiscrepancy(
                        discrepancy_type="wrong_entity",
                        severity="CRITICAL",
                        entity_key=s_key,
                        source_a="IntendedTarget",
                        source_b="SiblingEntity",
                        details=f"Sibling entity '{s_key}' mutated ({s_prev} -> {sibling_after.get(s_key)}) while operating on '{entity_name}'.",
                    ))

        return issues

    @staticmethod
    def reconcile_dashboard_and_ledger(
        dashboard_totals: Dict[str, Any],
        transactions: Sequence[Dict[str, Any]],
        budget_reported_spent: Optional[Any] = None,
    ) -> List[CrossModuleDiscrepancy]:
        """Reconciles Dashboard income/expense summaries and Budget spent against raw transaction list."""
        issues: List[CrossModuleDiscrepancy] = []
        inc_sum = sum(
            (CalculationValidator.to_decimal(t["amount"]) for t in transactions if str(t.get("type", "")).lower() == "income"),
            Decimal("0.00"),
        )
        exp_sum = sum(
            (CalculationValidator.to_decimal(t["amount"]) for t in transactions if str(t.get("type", "expense")).lower() == "expense"),
            Decimal("0.00"),
        )

        if "income" in dashboard_totals:
            dash_inc = CalculationValidator.to_decimal(dashboard_totals["income"])
            if abs(dash_inc - inc_sum) > Decimal("0.01"):
                issues.append(CrossModuleDiscrepancy(
                    "aggregate_drift", "HIGH", "income", "Dashboard", "TransactionsLedger",
                    f"Dashboard income {dash_inc} != Transactions income sum {inc_sum}.",
                ))

        if "expenses" in dashboard_totals:
            dash_exp = CalculationValidator.to_decimal(dashboard_totals["expenses"])
            if abs(dash_exp - exp_sum) > Decimal("0.01"):
                issues.append(CrossModuleDiscrepancy(
                    "aggregate_drift", "HIGH", "expenses", "Dashboard", "TransactionsLedger",
                    f"Dashboard expenses {dash_exp} != Transactions expense sum {exp_sum}.",
                ))

        if budget_reported_spent is not None:
            bud_exp = CalculationValidator.to_decimal(budget_reported_spent)
            if abs(bud_exp - exp_sum) > Decimal("0.01"):
                issues.append(CrossModuleDiscrepancy(
                    "aggregate_drift", "HIGH", "budget_spent", "BudgetsScreen", "TransactionsLedger",
                    f"Budget spent {bud_exp} != Transactions expense sum {exp_sum}.",
                ))

        return issues
