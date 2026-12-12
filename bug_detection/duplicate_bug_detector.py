# -*- coding: utf-8 -*-
"""
bug_detection/duplicate_bug_detector.py
Clusters and deduplicates bug reports using canonical error signatures plus
hybrid Token Jaccard + Character 3-gram Cosine lexical similarity.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class DeduplicationMatch:
    is_duplicate: bool
    canonical_bug_id: str
    similarity_score: float
    match_reason: str


class DuplicateBugDetector:
    """Maintains known defect clusters and detects duplicate failure reports across runs."""

    NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
    WORD_RE = re.compile(r"[a-z0-9_]+")

    def __init__(self, similarity_threshold: float = 0.72):
        self.threshold = similarity_threshold
        self._clusters: List[Dict[str, Any]] = []

    @classmethod
    def normalize_text(cls, text: str) -> str:
        s = (text or "").lower().strip()
        s = cls.NUMBER_RE.sub("<num>", s)
        return re.sub(r"\s+", " ", s)

    @classmethod
    def token_jaccard(cls, a: str, b: str) -> float:
        ta = set(cls.WORD_RE.findall(cls.normalize_text(a)))
        tb = set(cls.WORD_RE.findall(cls.normalize_text(b)))
        if not ta or not tb:
            return 0.0
        return len(ta & tb) / len(ta | tb)

    @classmethod
    def ngram_cosine(cls, a: str, b: str, n: int = 3) -> float:
        na, nb = cls.normalize_text(a), cls.normalize_text(b)
        if len(na) < n or len(nb) < n:
            return 1.0 if na == nb else 0.0
        ca = Counter(na[i : i + n] for i in range(len(na) - n + 1))
        cb = Counter(nb[i : i + n] for i in range(len(nb) - n + 1))
        common = set(ca.keys()) & set(cb.keys())
        dot = sum(ca[k] * cb[k] for k in common)
        mag_a = math.sqrt(sum(v * v for v in ca.values()))
        mag_b = math.sqrt(sum(v * v for v in cb.values()))
        if mag_a == 0.0 or mag_b == 0.0:
            return 0.0
        return dot / (mag_a * mag_b)

    def hybrid_similarity(self, bug_a: Dict[str, Any], bug_b: Dict[str, Any]) -> float:
        text_a = f"{bug_a.get('module', '')} {bug_a.get('category', '')} {bug_a.get('message', '')} {bug_a.get('scenario', '')}"
        text_b = f"{bug_b.get('module', '')} {bug_b.get('category', '')} {bug_b.get('message', '')} {bug_b.get('scenario', '')}"
        jacc = self.token_jaccard(text_a, text_b)
        cos = self.ngram_cosine(text_a, text_b)
        bonus = 0.15 if (bug_a.get("screen_id") and bug_a.get("screen_id") == bug_b.get("screen_id")) else 0.0
        return min(1.0, round(0.45 * jacc + 0.55 * cos + bonus, 4))

    def register_or_match(self, bug: Dict[str, Any]) -> DeduplicationMatch:
        """Checks if bug matches an existing cluster via exact crash/stack signature or fuzzy text similarity."""
        bug_id = str(bug.get("bug_id") or bug.get("defect_id") or f"BUG-{len(self._clusters) + 1:03d}")
        sig = str(bug.get("signature") or "").strip()

        best_score = 0.0
        best_cluster: Optional[Dict[str, Any]] = None

        for cl in self._clusters:
            if sig and cl.get("signature") and sig == cl["signature"]:
                cl["occurrences"] += 1
                cl["member_tests"].append(bug.get("test_case_id", ""))
                return DeduplicationMatch(True, cl["canonical_bug_id"], 1.0, "exact_signature_match")

            score = self.hybrid_similarity(bug, cl["representative"])
            if score > best_score:
                best_score = score
                best_cluster = cl

        if best_cluster is not None and best_score >= self.threshold:
            best_cluster["occurrences"] += 1
            best_cluster["member_tests"].append(bug.get("test_case_id", ""))
            return DeduplicationMatch(
                True,
                best_cluster["canonical_bug_id"],
                best_score,
                f"lexical_similarity_{best_score:.2f}",
            )

        self._clusters.append({
            "canonical_bug_id": bug_id,
            "signature": sig,
            "representative": dict(bug),
            "occurrences": 1,
            "member_tests": [bug.get("test_case_id", "")],
        })
        return DeduplicationMatch(False, bug_id, 0.0, "new_unique_bug")

    def clusters(self) -> List[Dict[str, Any]]:
        return list(self._clusters)
