# -*- coding: utf-8 -*-
"""
execution_recovery/retry_manager.py
Adaptive Retry Manager with exponential backoff, jitter, exception filtering,
circuit breaker protection, and recovery hook orchestration.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional, Tuple, Type


@dataclass
class RetryRecord:
    attempt: int
    succeeded: bool
    delay_sec: float
    error: str = ""


class CircuitBreakerOpenError(RuntimeError):
    """Raised when circuit breaker prevents further futile attempts."""


class CircuitBreaker:
    """Three-state circuit breaker (CLOSED -> OPEN -> HALF_OPEN) protecting unstable dependencies."""

    def __init__(self, failure_threshold: int = 3, recovery_timeout_sec: float = 30.0):
        self.failure_threshold = max(1, failure_threshold)
        self.recovery_timeout_sec = recovery_timeout_sec
        self.state = "CLOSED"
        self.failure_count = 0
        self.opened_at = 0.0

    def allow_request(self) -> bool:
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN":
            if (time.monotonic() - self.opened_at) >= self.recovery_timeout_sec:
                self.state = "HALF_OPEN"
                return True
            return False
        return True  # HALF_OPEN allows probe

    def record_success(self) -> None:
        self.failure_count = 0
        self.state = "CLOSED"

    def record_failure(self) -> None:
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"
            self.opened_at = time.monotonic()


class RetryManager:
    """Resilient execution wrapper with backoff, jitter, circuit breaker, and recovery callback."""

    def __init__(
        self,
        max_retries: int = 2,
        base_delay_sec: float = 0.5,
        max_delay_sec: float = 15.0,
        backoff_multiplier: float = 2.0,
        jitter_ratio: float = 0.1,
        circuit_breaker: Optional[CircuitBreaker] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ):
        self.max_retries = max(0, max_retries)
        self.base_delay_sec = base_delay_sec
        self.max_delay_sec = max_delay_sec
        self.backoff_multiplier = backoff_multiplier
        self.jitter_ratio = jitter_ratio
        self.circuit_breaker = circuit_breaker
        self._sleep = sleep_fn
        self.history: List[RetryRecord] = []

    def _compute_delay(self, attempt_idx: int) -> float:
        raw = min(self.max_delay_sec, self.base_delay_sec * (self.backoff_multiplier ** attempt_idx))
        if self.jitter_ratio > 0 and raw > 0:
            delta = raw * self.jitter_ratio
            raw = max(0.0, raw + random.uniform(-delta, delta))
        return round(raw, 4)

    def run(
        self,
        action_fn: Callable[[], Any],
        recovery_fn: Optional[Callable[[Exception, int], None]] = None,
        retry_on: Tuple[Type[BaseException], ...] = (Exception,),
        non_retryable: Tuple[Type[BaseException], ...] = (),
    ) -> Any:
        self.history = []
        last_err: Optional[BaseException] = None

        for attempt in range(self.max_retries + 1):
            if self.circuit_breaker and not self.circuit_breaker.allow_request():
                raise CircuitBreakerOpenError(f"Circuit breaker is {self.circuit_breaker.state}; aborting call.")
            try:
                res = action_fn()
                if self.circuit_breaker:
                    self.circuit_breaker.record_success()
                self.history.append(RetryRecord(attempt + 1, True, 0.0))
                return res
            except non_retryable as exc:
                self.history.append(RetryRecord(attempt + 1, False, 0.0, str(exc)))
                raise
            except retry_on as exc:
                last_err = exc
                if self.circuit_breaker:
                    self.circuit_breaker.record_failure()

                if attempt >= self.max_retries:
                    self.history.append(RetryRecord(attempt + 1, False, 0.0, str(exc)))
                    break

                delay = self._compute_delay(attempt)
                self.history.append(RetryRecord(attempt + 1, False, delay, str(exc)))
                if recovery_fn is not None:
                    try:
                        recovery_fn(exc, attempt + 1)
                    except Exception:
                        pass
                if delay > 0:
                    self._sleep(delay)

        assert last_err is not None
        raise last_err
