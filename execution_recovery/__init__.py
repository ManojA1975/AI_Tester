# -*- coding: utf-8 -*-
"""execution_recovery package exports."""

from .retry_manager import RetryManager, RetryRecord, CircuitBreaker, CircuitBreakerOpenError
from .wait_manager import WaitManager, WaitOutcome
from .failure_recovery import FailureRecovery, RecoveryStepResult
from .test_history import TestHistoryStore, TestHealthStats
from .test_scheduler import TestScheduler, ScheduledBatch
from .parallel_executor import ParallelExecutor, ParallelRunSummary
from .evidence_manager import EvidenceManager, EvidenceArtifact
from .screenshot_annotator import ScreenshotAnnotator, AnnotatedEvidence

__all__ = [
    "RetryManager",
    "RetryRecord",
    "CircuitBreaker",
    "CircuitBreakerOpenError",
    "WaitManager",
    "WaitOutcome",
    "FailureRecovery",
    "RecoveryStepResult",
    "TestHistoryStore",
    "TestHealthStats",
    "TestScheduler",
    "ScheduledBatch",
    "ParallelExecutor",
    "ParallelRunSummary",
    "EvidenceManager",
    "EvidenceArtifact",
    "ScreenshotAnnotator",
    "AnnotatedEvidence",
]
