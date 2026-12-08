# -*- coding: utf-8 -*-
"""Universal Resilience & Retry Recovery Test Suite."""

from core.ai_reasoner import AIReasoner
from test_executor import RetryManager


def test_ai_reasoner_falls_back_gracefully_without_network():
    reasoner = AIReasoner(provider="local")
    assert reasoner.active_backend() == "local_semantic"


def test_retry_manager_recovers_transient_failure():
    attempts = {"count": 0}

    def flaky_action():
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("Transient UI glitch")
        return "ok"

    assert RetryManager.execute_with_retry(flaky_action, max_retries=2, delay_sec=0.05) == "ok"
    assert attempts["count"] == 2
