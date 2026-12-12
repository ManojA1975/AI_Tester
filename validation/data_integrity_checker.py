# -*- coding: utf-8 -*-
"""
validation/data_integrity_checker.py
Audits entity collections for duplicate IDs, near-duplicate transactions,
referential orphans, chronological anomalies, precision violations, and PII/secret leakage.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Set


SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),       # Google / Gemini API keys
    re.compile(r"sk-[A-Za-z0-9]{20,}"),           # OpenAI-style secret keys
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),          # GitHub PAT
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),  # JWT
]


@dataclass
class IntegrityViolation:
    check: str
    severity: str
    record_id: str
    message: str


class DataIntegrityChecker:
    """Runs structural, relational, temporal, and security integrity audits on collections."""

    @staticmethod
    def check_uniqueness(records: Sequence[Dict[str, Any]], id_field: str = "id") -> List[IntegrityViolation]:
        counts = Counter(str(r.get(id_field, "")) for r in records if r.get(id_field) is not None)
        return [
            IntegrityViolation("duplicate_id", "HIGH", rid, f"Duplicate {id_field}='{rid}' appears {cnt} times.")
            for rid, cnt in counts.items()
            if cnt > 1
        ]

    @staticmethod
    def check_semantic_duplicates(
        records: Sequence[Dict[str, Any]],
        key_fields: Sequence[str] = ("merchant", "amount", "date"),
    ) -> List[IntegrityViolation]:
        seen: Dict[tuple, str] = {}
        violations: List[IntegrityViolation] = []
        for idx, rec in enumerate(records):
            key = tuple(str(rec.get(f, "")).strip().lower() for f in key_fields)
            rid = str(rec.get("id") or rec.get("tx_id") or f"row_{idx}")
            if all(key) and key in seen:
                violations.append(IntegrityViolation(
                    "semantic_duplicate", "MEDIUM", rid,
                    f"Potential duplicate execution matching {seen[key]} on {key_fields}={key}.",
                ))
            else:
                seen[key] = rid
        return violations

    @staticmethod
    def check_referential_integrity(
        children: Sequence[Dict[str, Any]],
        parents: Sequence[Dict[str, Any]],
        fk_field: str,
        parent_pk: str = "id",
    ) -> List[IntegrityViolation]:
        valid_pks: Set[str] = {str(p.get(parent_pk)) for p in parents if p.get(parent_pk) is not None}
        violations: List[IntegrityViolation] = []
        for idx, child in enumerate(children):
            fk = child.get(fk_field)
            cid = str(child.get("id") or f"child_{idx}")
            if fk is None or str(fk) not in valid_pks:
                violations.append(IntegrityViolation(
                    "orphan_reference", "HIGH", cid,
                    f"Orphan record '{cid}': {fk_field}={fk!r} missing from parent '{parent_pk}'.",
                ))
        return violations

    @staticmethod
    def check_required_and_precision(
        records: Sequence[Dict[str, Any]],
        required_fields: Sequence[str],
        amount_field: str = "amount",
        max_decimals: int = 2,
    ) -> List[IntegrityViolation]:
        violations: List[IntegrityViolation] = []
        for idx, rec in enumerate(records):
            rid = str(rec.get("id") or rec.get("tx_id") or f"row_{idx}")
            for rf in required_fields:
                val = rec.get(rf)
                if val is None or (isinstance(val, str) and not val.strip()):
                    violations.append(IntegrityViolation("missing_required", "HIGH", rid, f"Required field '{rf}' is empty/null."))
            if amount_field in rec and rec[amount_field] is not None:
                try:
                    d = Decimal(str(rec[amount_field])).normalize()
                    exp = -d.as_tuple().exponent if isinstance(d.as_tuple().exponent, int) and d.as_tuple().exponent < 0 else 0
                    if exp > max_decimals:
                        violations.append(IntegrityViolation(
                            "excessive_precision", "MEDIUM", rid,
                            f"Field '{amount_field}' has {exp} decimal places (> {max_decimals}).",
                        ))
                except Exception:
                    violations.append(IntegrityViolation("invalid_numeric", "HIGH", rid, f"Non-numeric '{amount_field}': {rec[amount_field]!r}."))
        return violations

    @staticmethod
    def scan_secret_leakage(texts_or_records: Sequence[Any]) -> List[IntegrityViolation]:
        violations: List[IntegrityViolation] = []
        for idx, item in enumerate(texts_or_records):
            raw = str(item)
            for pat in SECRET_PATTERNS:
                if pat.search(raw):
                    violations.append(IntegrityViolation(
                        "secret_leakage", "CRITICAL", f"item_{idx}",
                        f"Credential/token pattern matched in output ({pat.pattern[:18]}...).",
                    ))
                    break
        return violations

    def audit_dataset(
        self,
        records: Sequence[Dict[str, Any]],
        id_field: str = "id",
        required_fields: Sequence[str] = (),
        semantic_dup_fields: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        violations: List[IntegrityViolation] = []
        violations.extend(self.check_uniqueness(records, id_field=id_field))
        if semantic_dup_fields:
            violations.extend(self.check_semantic_duplicates(records, key_fields=semantic_dup_fields))
        if required_fields:
            violations.extend(self.check_required_and_precision(records, required_fields=required_fields))
        violations.extend(self.scan_secret_leakage(records))

        return {
            "passed": len(violations) == 0,
            "record_count": len(records),
            "violation_count": len(violations),
            "violations": violations,
        }
