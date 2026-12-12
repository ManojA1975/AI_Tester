# -*- coding: utf-8 -*-
"""
intelligence/test_data_factory.py
Deterministic, constraint-aware, domain-intelligent synthetic test data factory.
Supports valid, boundary, negative, security, i18n, and financial datasets with PII masking.
"""

from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

try:
    from faker import Faker
except ImportError:  # pragma: no cover
    Faker = None

from core.models import UIControl


SENSITIVE_FIELD_RE = re.compile(
    r"(password|passwd|pin|otp|cvv|secret|token|auth|pan|aadhaar|card|api[_-]?key|access[_-]?key|private[_-]?key)",
    re.I,
)


@dataclass
class FieldSpec:
    """Constraint specification for a target input field."""

    name: str
    field_type: str = "text"  # text, email, phone, mobile, password, otp, pin, amount, date, name, description, url
    min_len: int = 1
    max_len: int = 64
    min_value: Optional[Decimal] = None
    max_value: Optional[Decimal] = None
    pattern: Optional[str] = None
    required: bool = True
    sensitive: bool = False
    locale: str = "en_IN"


@dataclass
class DataBundle:
    """Typed multi-category test data set generated for a single field or entity."""

    field_name: str
    field_type: str
    valid: Any
    alternatives: List[Any] = field(default_factory=list)
    boundary_min: Any = None
    boundary_max: Any = None
    invalid: List[Any] = field(default_factory=list)
    security: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class TestDataFactory:
    __test__ = False

    """
    Reproducible test data generator using seeded PRNG + optional Faker,
    domain presets (finance, auth, general), and UIControl inference.
    """

    def __init__(self, seed: int = 42, locale: str = "en_IN"):
        self.seed = seed
        self.locale = locale
        self._rng = random.Random(seed)
        self._faker = Faker(locale) if Faker else None
        if self._faker is not None:
            self._faker.seed_instance(seed)

    def infer_field_type(self, control_or_name: Any) -> str:
        """Infers semantic field type from a UIControl or raw field name string."""
        if isinstance(control_or_name, UIControl):
            if control_or_name.password:
                return "password"
            raw = " ".join([
                control_or_name.hint,
                control_or_name.text,
                control_or_name.content_desc,
                control_or_name.resource_id.split("/")[-1],
            ]).lower()
        else:
            raw = str(control_or_name or "").lower()

        rules: List[Tuple[Tuple[str, ...], str]] = [
            (("otp", "verification code", "one time"), "otp"),
            (("pin", "mpin", "passcode"), "pin"),
            (("password", "passwd", "passphrase"), "password"),
            (("email", "e-mail", "mail"), "email"),
            (("phone", "mobile", "contact", "tel"), "mobile"),
            (("amount", "price", "budget", "target", "balance", "salary", "income", "expense", "rupee", "inr"), "amount"),
            (("date", "dob", "due", "deadline", "month", "year"), "date"),
            (("url", "website", "link"), "url"),
            (("merchant", "vendor", "title", "goal", "category", "name"), "name"),
            (("note", "desc", "comment", "message", "prompt", "query", "search"), "description"),
        ]
        for keywords, ftype in rules:
            if any(k in raw for k in keywords):
                return ftype
        return "text"

    def _stable_suffix(self, tag: str) -> str:
        digest = hashlib.sha256(f"{self.seed}:{tag}".encode("utf-8")).hexdigest()[:6]
        return digest

    def generate_for_spec(self, spec: FieldSpec, variant: str = "valid") -> Any:
        """Generates a single value satisfying or deliberately violating FieldSpec."""
        ftype = spec.field_type.lower()

        if ftype == "amount":
            lo = spec.min_value if spec.min_value is not None else Decimal("1.00")
            hi = spec.max_value if spec.max_value is not None else Decimal("50000.00")
            if variant == "valid":
                raw = Decimal(str(self._rng.randint(int(max(lo, 1)), int(max(hi, lo + 10)))))
                return f"{raw:.2f}"
            if variant == "boundary_min":
                return str(lo)
            if variant == "boundary_max":
                return str(hi)
            if variant == "negative":
                return "-500.00"
            return "abc_invalid"

        if ftype == "mobile":
            if variant == "valid":
                prefix = self._rng.choice(["9", "8", "7", "6"])
                rest = "".join(str(self._rng.randint(0, 9)) for _ in range(9))
                return f"{prefix}{rest}"
            if variant == "boundary_min":
                return "6000000000"
            if variant == "boundary_max":
                return "9999999999"
            return "12345"

        if ftype == "email":
            if variant == "valid":
                return f"qa.{self._stable_suffix(spec.name)}@example.org"
            if variant == "boundary_min":
                return "a@b.co"
            if variant == "boundary_max":
                return f"{'a' * 40}@{'b' * 20}.example.com"
            return "not-an-email@@example"

        if ftype == "otp":
            return "482910" if variant == "valid" else ("000000" if variant == "boundary_min" else "12ab")

        if ftype == "pin":
            return "2580" if variant == "valid" else ("0000" if variant == "boundary_min" else "12")

        if ftype == "password":
            if variant == "valid":
                return f"Kubyn#QA{self._stable_suffix(spec.name)}9!"
            if variant == "boundary_min":
                return "Aa1!abcd"[: max(1, spec.min_len)]
            return "123"

        if ftype == "date":
            base = date(2026, 12, 8)
            if variant == "valid":
                return (base + timedelta(days=self._rng.randint(1, 90))).isoformat()
            if variant == "boundary_min":
                return "1970-01-01"
            if variant == "boundary_max":
                return "2099-12-31"
            return "2026-02-30"

        if ftype == "url":
            return f"https://example.org/resource/{self._stable_suffix(spec.name)}" if variant == "valid" else "ht!tp://bad url"

        if ftype == "name":
            if variant == "valid":
                if self._faker:
                    return f"QA_{self._faker.word().capitalize()}_{self._stable_suffix(spec.name)[:4]}"
                return f"QA_Entity_{self._stable_suffix(spec.name)}"
            if variant == "boundary_min":
                return "A" * max(1, spec.min_len)
            if variant == "boundary_max":
                return "N" * min(spec.max_len, 80)
            return "   "

        # Generic text / description
        if variant == "valid":
            return f"QA synthetic note {self._stable_suffix(spec.name)}"
        if variant == "boundary_min":
            return "x" * max(1, spec.min_len)
        if variant == "boundary_max":
            return "M" * min(spec.max_len, 160)
        return "   "

    def build_bundle(self, control_or_spec: Any) -> DataBundle:
        """Creates a full positive/boundary/negative/security DataBundle for a field or UIControl."""
        if isinstance(control_or_spec, FieldSpec):
            spec = control_or_spec
        elif isinstance(control_or_spec, UIControl):
            ftype = self.infer_field_type(control_or_spec)
            spec = FieldSpec(
                name=control_or_spec.label() or control_or_spec.control_id,
                field_type=ftype,
                sensitive=bool(control_or_spec.password or SENSITIVE_FIELD_RE.search(control_or_spec.label())),
            )
        else:
            name = str(control_or_spec)
            spec = FieldSpec(
                name=name,
                field_type=self.infer_field_type(name),
                sensitive=bool(SENSITIVE_FIELD_RE.search(name)),
            )

        valid = self.generate_for_spec(spec, "valid")
        b_min = self.generate_for_spec(spec, "boundary_min")
        b_max = self.generate_for_spec(spec, "boundary_max")
        invalid = [self.generate_for_spec(spec, "negative"), "", "   "]
        security = [
            "' OR '1'='1",
            "<script>alert(1)</script>",
            "{{7*7}}",
            "../../../etc/passwd",
        ]
        return DataBundle(
            field_name=spec.name,
            field_type=spec.field_type,
            valid=valid,
            alternatives=[b_min, b_max],
            boundary_min=b_min,
            boundary_max=b_max,
            invalid=invalid,
            security=security,
            metadata={"sensitive": spec.sensitive, "seed": self.seed},
        )

    def generate_entity_payload(self, domain: str = "finance", index: int = 1) -> Dict[str, Any]:
        """Generates a self-consistent multi-field domain record (e.g. transaction, goal, budget, user)."""
        tag = f"{domain}_{index}_{self.seed}"
        suffix = self._stable_suffix(tag)
        if domain == "finance_goal":
            target = Decimal(str(self._rng.choice([10000, 25000, 50000, 80000])))
            saved = (target * Decimal("0.20")).quantize(Decimal("0.01"))
            return {
                "goal_name": f"Goal_{suffix}",
                "target_amount": float(target),
                "saved_amount": float(saved),
                "target_date": (date(2027, 1, 1) + timedelta(days=index * 30)).isoformat(),
            }
        if domain == "finance_transaction":
            return {
                "tx_id": f"TX-{suffix}",
                "merchant": f"Merchant_{suffix}",
                "category": self._rng.choice(["Food", "Transport", "Shopping", "Utilities", "Health"]),
                "tx_type": self._rng.choice(["expense", "income"]),
                "amount": float(Decimal(str(self._rng.randint(50, 5000)))),
                "date": (date(2026, 12, 8) - timedelta(days=index % 15)).isoformat(),
            }
        if domain == "auth":
            return {
                "username": f"user_{suffix}",
                "email": f"qa.{suffix}@example.org",
                "mobile": self.generate_for_spec(FieldSpec("mobile", "mobile"), "valid"),
                "password": self.generate_for_spec(FieldSpec("password", "password", sensitive=True), "valid"),
            }
        return {"id": f"REC-{suffix}", "label": f"Item_{suffix}", "created_at": datetime(2026, 12, 8, 12, 0).isoformat()}

    @staticmethod
    def redact_record(record: Dict[str, Any]) -> Dict[str, Any]:
        """Masks sensitive keys in dictionaries before persistence or logging."""
        sanitized: Dict[str, Any] = {}
        for k, v in record.items():
            if SENSITIVE_FIELD_RE.search(str(k)):
                s = str(v)
                sanitized[k] = f"***{s[-2:]}" if len(s) > 4 else "******"
            elif isinstance(v, dict):
                sanitized[k] = TestDataFactory.redact_record(v)
            else:
                sanitized[k] = v
        return sanitized
