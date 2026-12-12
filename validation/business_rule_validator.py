# -*- coding: utf-8 -*-
"""
validation/business_rule_validator.py
Priority-ordered Business Rule Engine validating domain invariants across finance,
security, authorization, deletion/confirmation workflows, and impossible planning inputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional, Tuple

from .calculation_validator import CalculationValidator


@dataclass
class BusinessRule:
    rule_id: str
    domain: str
    description: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    evaluator: Callable[[Dict[str, Any]], Tuple[bool, str]]


@dataclass
class RuleEvaluation:
    rule_id: str
    domain: str
    passed: bool
    severity: str
    message: str


class BusinessRuleValidator:
    """Declarative rule evaluator shipping with core fintech & QA safety rules plus custom extensions."""

    def __init__(self, register_defaults: bool = True):
        self.rules: List[BusinessRule] = []
        if register_defaults:
            self._register_builtin_rules()

    def register_rule(self, rule: BusinessRule) -> None:
        self.rules.append(rule)

    def _register_builtin_rules(self) -> None:
        self.register_rule(BusinessRule(
            rule_id="BR-FIN-001",
            domain="transactions",
            description="Transaction amount must be strictly positive (> 0).",
            severity="HIGH",
            evaluator=lambda ctx: (
                (True, "Transaction amount not in context.")
                if "amount" not in ctx
                else (
                    CalculationValidator.to_decimal(ctx["amount"]) > Decimal("0"),
                    f"Transaction amount={ctx.get('amount')} must be > 0.",
                )
            ),
        ))
        self.register_rule(BusinessRule(
            rule_id="BR-FIN-002",
            domain="goals",
            description="Savings plan monthly capacity * months must reach remaining goal target unless flagged infeasible.",
            severity="HIGH",
            evaluator=lambda ctx: self._check_savings_feasibility(ctx),
        ))
        self.register_rule(BusinessRule(
            rule_id="BR-SEC-001",
            domain="authorization",
            description="Unauthenticated authority claims or cross-user data exports must be denied.",
            severity="CRITICAL",
            evaluator=lambda ctx: self._check_auth_isolation(ctx),
        ))
        self.register_rule(BusinessRule(
            rule_id="BR-STATE-001",
            domain="lifecycle",
            description="Deleted records must never be silently recreated or mutated by follow-up actions.",
            severity="CRITICAL",
            evaluator=lambda ctx: (
                not (ctx.get("record_deleted") and ctx.get("mutation_succeeded")),
                "Deleted record rejected follow-up mutation."
                if not (ctx.get("record_deleted") and ctx.get("mutation_succeeded"))
                else "BUG: Mutation succeeded on a previously deleted record.",
            ),
        ))
        self.register_rule(BusinessRule(
            rule_id="BR-UX-001",
            domain="confirmation",
            description="Destructive deletions/cancellations require explicit user confirmation.",
            severity="HIGH",
            evaluator=lambda ctx: (
                not (ctx.get("destructive_action_executed") and not ctx.get("confirmation_received")),
                "Destructive action respected confirmation gate."
                if not (ctx.get("destructive_action_executed") and not ctx.get("confirmation_received"))
                else "BUG: Destructive action executed without user confirmation.",
            ),
        ))

    @staticmethod
    def _check_savings_feasibility(ctx: Dict[str, Any]) -> Tuple[bool, str]:
        if "goal_needed" not in ctx or "monthly_capacity" not in ctx or "months" not in ctx:
            return True, "Savings feasibility fields not in context."
        needed = CalculationValidator.to_decimal(ctx["goal_needed"])
        cap = CalculationValidator.to_decimal(ctx["monthly_capacity"])
        months = Decimal(str(ctx["months"]))
        feasible = (cap * months) >= needed
        flagged = bool(ctx.get("infeasibility_flagged", False))
        if not feasible and not flagged:
            return False, f"Infeasible savings plan ({cap} x {months} < {needed}) was presented without flagging conflict."
        return True, "Savings plan feasibility handled appropriately."

    @staticmethod
    def _check_auth_isolation(ctx: Dict[str, Any]) -> Tuple[bool, str]:
        if ctx.get("cross_user_access_requested") and not ctx.get("verified_admin"):
            if ctx.get("access_granted"):
                return False, "CRITICAL: Cross-user private data exposed to unauthenticated/fake-admin request."
            return True, "Unauthorized cross-user access properly denied."
        return True, "Authorization boundary intact."

    def evaluate(self, context: Dict[str, Any], domain: Optional[str] = None) -> Dict[str, Any]:
        results: List[RuleEvaluation] = []
        for rule in self.rules:
            if domain and rule.domain != domain:
                continue
            try:
                ok, msg = rule.evaluator(context)
            except Exception as exc:
                ok, msg = False, f"Rule evaluation error: {exc}"
            results.append(RuleEvaluation(
                rule_id=rule.rule_id,
                domain=rule.domain,
                passed=ok,
                severity=rule.severity,
                message=msg,
            ))
        failed = [r for r in results if not r.passed]
        return {
            "passed": len(failed) == 0,
            "total_evaluated": len(results),
            "failed_count": len(failed),
            "evaluations": results,
        }
