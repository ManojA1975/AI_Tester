# -*- coding: utf-8 -*-
"""
monitoring/network_monitor.py
Tracks API traffic latency, HTTP error rates, payload sizes, cleartext HTTP security
violations, and Android device connectivity/network mode checks via ADB.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class NetworkEvent:
    method: str
    url: str
    status_code: int
    latency_ms: float
    request_bytes: int = 0
    response_bytes: int = 0
    error: str = ""


class NetworkMonitor:
    """Captures and audits mobile API traffic and connectivity health."""

    def __init__(self, slow_threshold_ms: float = 2000.0):
        self.slow_threshold_ms = slow_threshold_ms
        self.events: List[NetworkEvent] = []

    def record(self, event: NetworkEvent) -> None:
        self.events.append(event)

    def summarize(self) -> Dict[str, Any]:
        total = len(self.events)
        if total == 0:
            return {"total_requests": 0, "error_rate_pct": 0.0, "cleartext_violations": []}

        server_errors = [e for e in self.events if e.status_code >= 500 or e.error]
        client_errors = [e for e in self.events if 400 <= e.status_code < 500]
        slow = [e for e in self.events if e.latency_ms > self.slow_threshold_ms]
        cleartext = [
            e.url for e in self.events
            if e.url.lower().startswith("http://")
            and "127.0.0.1" not in e.url
            and "localhost" not in e.url.lower()
        ]
        latencies = sorted(e.latency_ms for e in self.events)
        p95_idx = min(len(latencies) - 1, max(0, math.ceil(0.95 * len(latencies)) - 1))

        return {
            "total_requests": total,
            "server_error_count": len(server_errors),
            "client_error_count": len(client_errors),
            "error_rate_pct": round(len(server_errors) / total * 100.0, 2),
            "slow_request_count": len(slow),
            "p95_latency_ms": round(latencies[p95_idx], 2),
            "total_tx_bytes": sum(e.request_bytes for e in self.events),
            "total_rx_bytes": sum(e.response_bytes for e in self.events),
            "cleartext_violations": cleartext,
        }

    @staticmethod
    def get_device_network_state(device_manager) -> Dict[str, Any]:
        """Inspects active WiFi / mobile data state via ADB."""
        code, out, _ = device_manager.run_adb(["shell", "dumpsys", "connectivity"], timeout_sec=10)
        if code != 0:
            return {"connected": False, "transport": "unknown"}
        low = out.lower()
        has_wifi = "type: wifi" in low and "state: connected" in low
        has_cell = "type: mobile" in low and "state: connected" in low
        return {
            "connected": has_wifi or has_cell or ("state: connected" in low),
            "wifi_connected": has_wifi,
            "cellular_connected": has_cell,
        }
