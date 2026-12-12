# -*- coding: utf-8 -*-
"""
validation/calculation_validator.py
Exact Decimal financial & quantitative validation engine.
Prevents IEEE-754 floating-point drift, parses Indian/international currency notation
(e.g. '₹1,50,000', '1.5 lakhs'), and reconciles balances, budgets, goals, splits, and EMI.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, Iterable, List, Tuple


CURRENCY_RE = re.compile(r"^\s*([+-])?\s*(?:[₹$€£]|INR|USD|RS\.?)?\s*([+-]?[\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|k|m)?\s*$", re.I)


@dataclass
class CalculationCheck:
    passed: bool
    name: str
    expected: Decimal
    actual: Decimal
    difference: Decimal
    message: str


class CalculationValidator:
    """Arbitrary-precision Decimal verifier for personal finance & commerce calculations."""

    MULTIPLIERS = {
        "k": Decimal("1000"),
        "lakh": Decimal("100000"),
        "lakhs": Decimal("100000"),
        "lac": Decimal("100000"),
        "lacs": Decimal("100000"),
        "m": Decimal("1000000"),
        "crore": Decimal("10000000"),
        "crores": Decimal("10000000"),
        "cr": Decimal("10000000"),
    }

    @classmethod
    def to_decimal(cls, value: Any, scale: int = 2) -> Decimal:
        """Parses numbers, numeric strings, or formatted currency ('₹1,50,000', '1.5 lakhs') into Decimal."""
        if isinstance(value, Decimal):
            return value.quantize(Decimal(10) ** -scale, rounding=ROUND_HALF_UP)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return Decimal(str(value)).quantize(Decimal(10) ** -scale, rounding=ROUND_HALF_UP)

        s = str(value or "").strip()
        m = CURRENCY_RE.match(s)
        if m:
            sign = -1 if (m.group(1) == "-" or m.group(2).startswith("-")) else 1
            num_str = m.group(2).lstrip("+-").replace(",", "")
            unit = (m.group(3) or "").lower()
            mult = cls.MULTIPLIERS.get(unit, Decimal("1"))
            val = Decimal(num_str) * mult * sign
            return val.quantize(Decimal(10) ** -scale, rounding=ROUND_HALF_UP)
        try:
            return Decimal(s.replace(",", "")).quantize(Decimal(10) ** -scale, rounding=ROUND_HALF_UP)
        except InvalidOperation as exc:
            raise ValueError(f"Cannot parse financial value {value!r}") from exc

    @classmethod
    def verify_balance_equation(
        cls,
        opening_balance: Any,
        incomes: Iterable[Any],
        expenses: Iterable[Any],
        reported_closing: Any,
        tolerance: Any = "0.01",
    ) -> CalculationCheck:
        open_d = cls.to_decimal(opening_balance)
        inc_sum = sum((cls.to_decimal(x) for x in incomes), Decimal("0.00"))
        exp_sum = sum((cls.to_decimal(x) for x in expenses), Decimal("0.00"))
        expected = (open_d + inc_sum - exp_sum).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        actual = cls.to_decimal(reported_closing)
        diff = abs(expected - actual)
        tol = cls.to_decimal(tolerance)
        ok = diff <= tol
        return CalculationCheck(
            passed=ok,
            name="balance_conservation",
            expected=expected,
            actual=actual,
            difference=diff,
            message=(
                f"Closing balance {actual} matches expected {expected} (open={open_d} + inc={inc_sum} - exp={exp_sum})."
                if ok
                else f"Balance mismatch: expected {expected}, reported {actual} (diff={diff})."
            ),
        )

    @classmethod
    def verify_budget_utilization(
        cls,
        budget_limit: Any,
        expenses: Iterable[Any],
        reported_spent: Any,
        reported_remaining: Any,
    ) -> List[CalculationCheck]:
        limit_d = cls.to_decimal(budget_limit)
        expected_spent = sum((cls.to_decimal(x) for x in expenses), Decimal("0.00"))
        expected_rem = (limit_d - expected_spent).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        actual_spent = cls.to_decimal(reported_spent)
        actual_rem = cls.to_decimal(reported_remaining)

        return [
            CalculationCheck(
                passed=abs(expected_spent - actual_spent) <= Decimal("0.01"),
                name="budget_spent_sum",
                expected=expected_spent,
                actual=actual_spent,
                difference=abs(expected_spent - actual_spent),
                message=f"Spent {actual_spent} vs summed expenses {expected_spent}.",
            ),
            CalculationCheck(
                passed=abs(expected_rem - actual_rem) <= Decimal("0.01"),
                name="budget_remaining",
                expected=expected_rem,
                actual=actual_rem,
                difference=abs(expected_rem - actual_rem),
                message=f"Remaining {actual_rem} vs expected {expected_rem} (limit={limit_d}).",
            ),
        ]

    @classmethod
    def verify_goal_contribution(
        cls,
        initial_saved: Any,
        contributions: Iterable[Any],
        target_amount: Any,
        reported_saved: Any,
    ) -> Dict[str, Any]:
        saved_exp = cls.to_decimal(initial_saved) + sum((cls.to_decimal(c) for c in contributions), Decimal("0.00"))
        target_d = cls.to_decimal(target_amount)
        actual_d = cls.to_decimal(reported_saved)
        overflow = max(Decimal("0.00"), saved_exp - target_d)
        ok = abs(saved_exp - actual_d) <= Decimal("0.01")
        return {
            "passed": ok,
            "expected_saved": str(saved_exp),
            "actual_saved": str(actual_d),
            "target_amount": str(target_d),
            "overflow_amount": str(overflow),
            "progress_pct": float(((saved_exp / target_d) * Decimal("100")).quantize(Decimal("0.01"))) if target_d > 0 else 0.0,
        }

    @classmethod
    def verify_split_conservation(cls, total_amount: Any, shares: Iterable[Any]) -> CalculationCheck:
        total_d = cls.to_decimal(total_amount)
        summed = sum((cls.to_decimal(s) for s in shares), Decimal("0.00"))
        diff = abs(total_d - summed)
        ok = diff <= Decimal("0.01")
        return CalculationCheck(
            passed=ok,
            name="split_conservation",
            expected=total_d,
            actual=summed,
            difference=diff,
            message=f"Split shares sum {summed} equals total {total_d}." if ok else f"Split drift: shares sum {summed} != {total_d}.",
        )
