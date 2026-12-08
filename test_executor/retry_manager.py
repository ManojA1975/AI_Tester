"""
retry_manager.py
Manages flakiness resilience, UI recovery between retries, and exponential backoff.
"""

import time
from typing import Callable, Any, Optional

class RetryManager:
    @staticmethod
    def execute_with_retry(
        action_fn: Callable[[], Any],
        max_retries: int = 2,
        delay_sec: float = 1.0,
        recovery_fn: Optional[Callable[[], None]] = None
    ) -> Any:
        last_error = None
        for attempt in range(max_retries + 1):
            try:
                return action_fn()
            except Exception as e:
                last_error = e
                print(f"[RetryManager] Attempt {attempt + 1}/{max_retries + 1} failed: {e}")
                if recovery_fn and attempt < max_retries:
                    try:
                        recovery_fn()
                    except Exception as rec_err:
                        print(f"[RetryManager] Recovery action failed: {rec_err}")
                time.sleep(delay_sec * (attempt + 1))
        raise last_error
