# -*- coding: utf-8 -*-
"""
intelligence/state_manager.py
Finite State Machine (FSM), Snapshot Checkpointer, Drift Detector, and Invariant Engine
for tracking UI + Domain state consistency across multi-step mobile test flows.
"""

from __future__ import annotations

import copy
import hashlib
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from core.models import AppModel, ScreenNode


@dataclass
class StateSnapshot:
    snapshot_id: str
    screen_id: str
    screen_fingerprint: str
    timestamp: float
    entities: Dict[str, Any] = field(default_factory=dict)
    auth_authenticated: bool = False
    modal_stack: List[str] = field(default_factory=list)
    digest: str = ""

    def compute_digest(self) -> str:
        payload = f"{self.screen_id}|{self.screen_fingerprint}|{sorted(self.entities.items())}|{self.auth_authenticated}"
        self.digest = hashlib.sha256(payload.encode("utf-8", errors="replace")).hexdigest()[:16]
        return self.digest


@dataclass
class TransitionRecord:
    from_state: str
    to_state: str
    action: str
    locator: str
    succeeded: bool
    timestamp: float
    duration_ms: float = 0.0


@dataclass
class StateDiff:
    screen_changed: bool
    added_entities: Dict[str, Any] = field(default_factory=dict)
    removed_entities: Dict[str, Any] = field(default_factory=dict)
    modified_entities: Dict[str, Tuple[Any, Any]] = field(default_factory=dict)
    digest_changed: bool = False


class StateManager:
    """
    Tracks expected vs observed application state, supports checkpoint/rollback,
    detects stale/ghost entities, and measures FSM transition coverage.
    """

    def __init__(self, app_model: Optional[AppModel] = None):
        self.app_model = app_model
        self.snapshots: List[StateSnapshot] = []
        self.checkpoints: Dict[str, StateSnapshot] = {}
        self.transitions: List[TransitionRecord] = []
        self._expected_entities: Dict[str, Any] = {}
        self._invariants: List[Tuple[str, Callable[[StateSnapshot], Tuple[bool, str]]]] = []
        self._visited_states: Set[str] = set()
        self._covered_edges: Set[Tuple[str, str, str]] = set()

    def register_invariant(self, name: str, predicate: Callable[[StateSnapshot], Tuple[bool, str]]) -> None:
        self._invariants.append((name, predicate))

    def set_expected_entity(self, entity_key: str, value: Any) -> None:
        self._expected_entities[entity_key] = copy.deepcopy(value)

    def remove_expected_entity(self, entity_key: str) -> None:
        self._expected_entities.pop(entity_key, None)

    def capture_snapshot(
        self,
        screen: Optional[ScreenNode] = None,
        screen_id: str = "",
        screen_fingerprint: str = "",
        entities: Optional[Dict[str, Any]] = None,
        auth_authenticated: bool = False,
        modal_stack: Optional[List[str]] = None,
    ) -> StateSnapshot:
        sid = screen.screen_id if screen else screen_id
        fp = screen.fingerprint if screen else screen_fingerprint
        snap = StateSnapshot(
            snapshot_id=f"SNAP-{len(self.snapshots) + 1:04d}",
            screen_id=sid,
            screen_fingerprint=fp,
            timestamp=time.time(),
            entities=copy.deepcopy(entities if entities is not None else self._expected_entities),
            auth_authenticated=auth_authenticated,
            modal_stack=list(modal_stack or []),
        )
        snap.compute_digest()
        self.snapshots.append(snap)
        if sid:
            self._visited_states.add(sid)
        return snap

    def save_checkpoint(self, label: str) -> StateSnapshot:
        if not self.snapshots:
            snap = self.capture_snapshot(screen_id="ROOT")
        else:
            snap = copy.deepcopy(self.snapshots[-1])
        self.checkpoints[label] = snap
        return snap

    def rollback_to_checkpoint(self, label: str) -> Optional[StateSnapshot]:
        snap = self.checkpoints.get(label)
        if snap is None:
            return None
        restored = copy.deepcopy(snap)
        self._expected_entities = copy.deepcopy(restored.entities)
        self.snapshots.append(restored)
        return restored

    def record_transition(
        self,
        from_screen: str,
        to_screen: str,
        action: str,
        locator: str = "",
        succeeded: bool = True,
        duration_ms: float = 0.0,
    ) -> TransitionRecord:
        rec = TransitionRecord(
            from_state=from_screen,
            to_state=to_screen,
            action=action,
            locator=locator,
            succeeded=succeeded,
            timestamp=time.time(),
            duration_ms=duration_ms,
        )
        self.transitions.append(rec)
        self._visited_states.update({s for s in (from_screen, to_screen) if s})
        if succeeded and from_screen and to_screen:
            self._covered_edges.add((from_screen, to_screen, locator))
        return rec

    @staticmethod
    def diff_snapshots(before: StateSnapshot, after: StateSnapshot) -> StateDiff:
        added = {k: v for k, v in after.entities.items() if k not in before.entities}
        removed = {k: v for k, v in before.entities.items() if k not in after.entities}
        modified = {
            k: (before.entities[k], after.entities[k])
            for k in before.entities.keys() & after.entities.keys()
            if before.entities[k] != after.entities[k]
        }
        return StateDiff(
            screen_changed=before.screen_id != after.screen_id or before.screen_fingerprint != after.screen_fingerprint,
            added_entities=added,
            removed_entities=removed,
            modified_entities=modified,
            digest_changed=before.digest != after.digest,
        )

    def detect_state_drift(self, observed_entities: Dict[str, Any]) -> Dict[str, Any]:
        """Compares expected logical state ledger against freshly observed UI/API state."""
        stale: List[str] = []
        ghost: List[str] = []
        mismatched: Dict[str, Dict[str, Any]] = {}

        for key, exp_val in self._expected_entities.items():
            if key not in observed_entities:
                stale.append(key)
            elif observed_entities[key] != exp_val:
                mismatched[key] = {"expected": exp_val, "observed": observed_entities[key]}

        for key in observed_entities:
            if key not in self._expected_entities:
                ghost.append(key)

        return {
            "in_sync": not stale and not ghost and not mismatched,
            "missing_from_observed": stale,
            "unexpected_ghost_entities": ghost,
            "mismatched_values": mismatched,
        }

    def verify_invariants(self, snapshot: Optional[StateSnapshot] = None) -> List[Dict[str, Any]]:
        snap = snapshot or (self.snapshots[-1] if self.snapshots else None)
        if snap is None:
            return []
        failures = []
        for name, fn in self._invariants:
            try:
                ok, reason = fn(snap)
            except Exception as exc:
                ok, reason = False, f"Invariant raised error: {exc}"
            if not ok:
                failures.append({"invariant": name, "reason": reason, "snapshot_id": snap.snapshot_id})
        return failures

    def coverage_report(self) -> Dict[str, Any]:
        total_screens = len(self.app_model.screens) if self.app_model else len(self._visited_states)
        total_edges = len(self.app_model.edges) if self.app_model else len(self._covered_edges)
        screen_pct = (len(self._visited_states) / total_screens * 100.0) if total_screens else 100.0
        edge_pct = (len(self._covered_edges) / total_edges * 100.0) if total_edges else 100.0
        return {
            "visited_screens": sorted(self._visited_states),
            "screen_coverage_pct": round(screen_pct, 2),
            "edge_coverage_pct": round(edge_pct, 2),
            "total_transitions": len(self.transitions),
            "failed_transitions": sum(1 for t in self.transitions if not t.succeeded),
        }
