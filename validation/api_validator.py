# -*- coding: utf-8 -*-
"""
validation/api_validator.py
Validates HTTP/JSON API responses: status codes, latency SLAs, security headers,
recursive structural schema contracts, and baseline contract drift detection.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None


@dataclass
class ValidationFinding:
    check: str
    passed: bool
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW, INFO
    message: str
    path: str = "$"


@dataclass
class APIValidationReport:
    passed: bool
    status_code: int
    latency_ms: float
    findings: List[ValidationFinding] = field(default_factory=list)

    def failures(self) -> List[ValidationFinding]:
        return [f for f in self.findings if not f.passed]


class APIValidator:
    """Contract, SLA, and response-drift validator for mobile backend APIs."""

    SECRET_LEAK_RE = re.compile(r"(api[_-]?key|secret[_-]?key|bearer\s+[A-Za-z0-9._-]+|password)", re.I)

    def validate_schema(self, payload: Any, schema: Dict[str, Any], path: str = "$") -> List[ValidationFinding]:
        """Recursive lightweight JSON Schema validator (type, required, properties, items, enum, pattern, min/max)."""
        findings: List[ValidationFinding] = []
        expected_type = schema.get("type")
        type_map = {
            "object": dict,
            "array": list,
            "string": str,
            "integer": int,
            "number": (int, float),
            "boolean": bool,
            "null": type(None),
        }
        if expected_type and expected_type in type_map:
            # Exclude bool from int/number checks in Python
            ok = isinstance(payload, type_map[expected_type]) and not (
                expected_type in ("integer", "number") and isinstance(payload, bool)
            )
            if not ok:
                findings.append(ValidationFinding(
                    "schema_type", False, "HIGH",
                    f"Expected type '{expected_type}', got '{type(payload).__name__}'.", path,
                ))
                return findings

        if "enum" in schema and payload not in schema["enum"]:
            findings.append(ValidationFinding(
                "schema_enum", False, "MEDIUM",
                f"Value {payload!r} not in allowed enum {schema['enum']}.", path,
            ))

        if isinstance(payload, str):
            if "minLength" in schema and len(payload) < schema["minLength"]:
                findings.append(ValidationFinding("schema_min_len", False, "MEDIUM", f"Length {len(payload)} < minLength {schema['minLength']}.", path))
            if "maxLength" in schema and len(payload) > schema["maxLength"]:
                findings.append(ValidationFinding("schema_max_len", False, "MEDIUM", f"Length {len(payload)} > maxLength {schema['maxLength']}.", path))
            if "pattern" in schema and not re.search(schema["pattern"], payload):
                findings.append(ValidationFinding("schema_pattern", False, "HIGH", f"String does not match pattern {schema['pattern']!r}.", path))

        if isinstance(payload, (int, float)) and not isinstance(payload, bool):
            if "minimum" in schema and payload < schema["minimum"]:
                findings.append(ValidationFinding("schema_minimum", False, "HIGH", f"Value {payload} < minimum {schema['minimum']}.", path))
            if "maximum" in schema and payload > schema["maximum"]:
                findings.append(ValidationFinding("schema_maximum", False, "HIGH", f"Value {payload} > maximum {schema['maximum']}.", path))

        if isinstance(payload, dict):
            for req in schema.get("required", []):
                if req not in payload or payload[req] is None:
                    findings.append(ValidationFinding("schema_required", False, "HIGH", f"Missing required key '{req}'.", f"{path}.{req}"))
            for key, sub_schema in schema.get("properties", {}).items():
                if key in payload:
                    findings.extend(self.validate_schema(payload[key], sub_schema, f"{path}.{key}"))

        if isinstance(payload, list) and "items" in schema:
            for idx, item in enumerate(payload):
                findings.extend(self.validate_schema(item, schema["items"], f"{path}[{idx}]"))

        if not findings and path == "$":
            findings.append(ValidationFinding("schema_contract", True, "INFO", "Payload satisfies JSON schema contract.", "$"))
        return findings

    @staticmethod
    def detect_contract_drift(baseline: Any, current: Any, path: str = "$") -> List[ValidationFinding]:
        """Compares baseline vs current JSON structures to flag breaking removals or type changes."""
        findings: List[ValidationFinding] = []
        if type(baseline) is not type(current):
            findings.append(ValidationFinding(
                "contract_drift_type", False, "HIGH",
                f"Type drifted from {type(baseline).__name__} to {type(current).__name__}.", path,
            ))
            return findings

        if isinstance(baseline, dict):
            for k in baseline:
                if k not in current:
                    findings.append(ValidationFinding("contract_drift_removed_key", False, "HIGH", f"Key '{k}' removed from API response.", f"{path}.{k}"))
                else:
                    findings.extend(APIValidator.detect_contract_drift(baseline[k], current[k], f"{path}.{k}"))
            for k in current:
                if k not in baseline:
                    findings.append(ValidationFinding("contract_drift_added_key", True, "INFO", f"New additive key '{k}' observed.", f"{path}.{k}"))

        elif isinstance(baseline, list) and baseline and current:
            findings.extend(APIValidator.detect_contract_drift(baseline[0], current[0], f"{path}[0]"))

        return findings

    def validate_response(
        self,
        status_code: int,
        body: Any,
        headers: Optional[Dict[str, str]] = None,
        latency_ms: float = 0.0,
        expected_status: Tuple[int, ...] = (200, 201),
        max_latency_ms: float = 2000.0,
        schema: Optional[Dict[str, Any]] = None,
        baseline_body: Optional[Any] = None,
    ) -> APIValidationReport:
        findings: List[ValidationFinding] = []
        headers_low = {str(k).lower(): str(v) for k, v in (headers or {}).items()}

        status_ok = status_code in expected_status
        findings.append(ValidationFinding(
            "http_status", status_ok, "CRITICAL" if not status_ok else "INFO",
            f"Status {status_code} {'matches' if status_ok else 'not in'} expected {expected_status}.",
        ))

        lat_ok = latency_ms <= max_latency_ms
        findings.append(ValidationFinding(
            "latency_sla", lat_ok, "MEDIUM" if not lat_ok else "INFO",
            f"Latency {latency_ms:.1f}ms <= SLA {max_latency_ms:.1f}ms." if lat_ok else f"Latency {latency_ms:.1f}ms breached SLA {max_latency_ms:.1f}ms.",
        ))

        # Check sensitive disclosure in body/headers
        raw_text = f"{body} {headers_low}"
        if self.SECRET_LEAK_RE.search(raw_text):
            findings.append(ValidationFinding(
                "secret_exposure", False, "CRITICAL",
                "Potential credential/secret pattern detected in API response.",
            ))

        if schema is not None:
            findings.extend(self.validate_schema(body, schema))

        if baseline_body is not None:
            findings.extend(self.detect_contract_drift(baseline_body, body))

        overall_ok = all(f.passed for f in findings)
        return APIValidationReport(passed=overall_ok, status_code=status_code, latency_ms=latency_ms, findings=findings)

    def probe_live_endpoint(
        self,
        method: str,
        url: str,
        expected_status: Tuple[int, ...] = (200,),
        max_latency_ms: float = 2500.0,
        schema: Optional[Dict[str, Any]] = None,
        timeout_sec: float = 10.0,
        **request_kwargs: Any,
    ) -> APIValidationReport:
        """Executes a live HTTP request when network endpoint validation is configured."""
        if requests is None:
            return APIValidationReport(False, 0, 0.0, [ValidationFinding("http_client", False, "CRITICAL", "requests package unavailable.")])
        t0 = time.perf_counter()
        resp = requests.request(method.upper(), url, timeout=timeout_sec, **request_kwargs)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        try:
            body = resp.json()
        except Exception:
            body = resp.text
        return self.validate_response(
            status_code=resp.status_code,
            body=body,
            headers=dict(resp.headers),
            latency_ms=elapsed_ms,
            expected_status=expected_status,
            max_latency_ms=max_latency_ms,
            schema=schema,
        )
