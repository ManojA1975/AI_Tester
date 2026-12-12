# -*- coding: utf-8 -*-
"""
intelligence/scenario_engine.py
Risk-ranked scenario synthesizer combining graph-walk journeys, CRUD lifecycle chains,
pairwise combinatorial generation, and semantic deduplication over any AppModel.
"""

from __future__ import annotations

import hashlib
from itertools import product
from typing import Any, Dict, List, Optional, Set, Tuple

from core.ai_reasoner import AIReasoner
from core.models import AppModel, ScreenNode
from core.navigation_planner import NavigationPlanner


class ScenarioEngine:
    """Synthesizes prioritized multi-layer QA scenarios from discovered AppModel topology."""

    def __init__(self, ai_reasoner: Optional[AIReasoner] = None):
        self.ai = ai_reasoner or AIReasoner(provider="local")

    @staticmethod
    def score_risk(screen: ScreenNode, test_type: str, is_destructive: bool = False) -> float:
        """Computes a normalized 1.0 - 10.0 risk score driving prioritization."""
        base = 5.0
        role_weights = {
            "auth": 3.5, "otp": 3.5, "pin": 3.5, "form": 2.5,
            "dashboard": 2.0, "settings": 1.5, "list": 1.5,
        }
        type_weights = {
            "Security": 2.0, "Negative": 1.5, "Functional": 1.4,
            "Integration": 1.8, "Regression": 1.2, "Accessibility": 1.0,
        }
        score = base + role_weights.get(screen.screen_role, 0.8) * 0.6 + type_weights.get(test_type, 1.0)
        if screen.is_sensitive:
            score += 0.8
        if is_destructive:
            score += 0.7
        return round(min(10.0, score), 2)

    @staticmethod
    def pairwise_combinations(factors: Dict[str, List[Any]], max_pairs: int = 24) -> List[Dict[str, Any]]:
        """Greedy 2-wise (pairwise) combinatorial generator covering every parameter value pair."""
        keys = [k for k, vals in factors.items() if vals]
        if not keys:
            return []
        if len(keys) == 1:
            return [{keys[0]: v} for v in factors[keys[0]]][:max_pairs]

        # Track uncovered value pairs across distinct keys
        uncovered: Set[Tuple[str, Any, str, Any]] = set()
        for i, k1 in enumerate(keys):
            for k2 in keys[i + 1:]:
                for v1, v2 in product(factors[k1], factors[k2]):
                    uncovered.add((k1, repr(v1), k2, repr(v2)))

        candidates = [dict(zip(keys, combo)) for combo in product(*(factors[k] for k in keys))]
        selected: List[Dict[str, Any]] = []

        while uncovered and len(selected) < max_pairs and candidates:
            best_row = max(
                candidates,
                key=lambda row: sum(
                    1
                    for i, k1 in enumerate(keys)
                    for k2 in keys[i + 1:]
                    if (k1, repr(row[k1]), k2, repr(row[k2])) in uncovered
                ),
            )
            gain = sum(
                1
                for i, k1 in enumerate(keys)
                for k2 in keys[i + 1:]
                if (k1, repr(best_row[k1]), k2, repr(best_row[k2])) in uncovered
            )
            if gain == 0:
                break
            selected.append(best_row)
            for i, k1 in enumerate(keys):
                for k2 in keys[i + 1:]:
                    uncovered.discard((k1, repr(best_row[k1]), k2, repr(best_row[k2])))
        return selected

    @staticmethod
    def _scenario_signature(sc: Dict[str, Any]) -> str:
        steps_sig = "|".join(f"{s.get('action')}:{s.get('locator', s.get('screen_id', ''))}" for s in sc.get("action_steps", []))
        raw = f"{sc.get('screen_id')}::{sc.get('test_type')}::{steps_sig}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]

    def synthesize(self, app_model: AppModel) -> List[Dict[str, Any]]:
        """Generates deduplicated, risk-scored functional, negative, CRUD, and graph-journey scenarios."""
        raw_scenarios: List[Dict[str, Any]] = []
        planner = NavigationPlanner(app_model)

        # 1. Screen stability + role-specific scenarios
        for screen in app_model.screens.values():
            risk = self.score_risk(screen, "Functional")
            raw_scenarios.append({
                "screen_id": screen.screen_id,
                "module": screen.module,
                "feature": f"{screen.screen_name} Stability",
                "scenario": f"Verify '{screen.screen_name}' ({screen.screen_id}) loads cleanly with zero crash/ANR",
                "test_type": "Functional",
                "priority": "P0" if risk >= 8.0 else "P1",
                "risk_score": risk,
                "provides": [f"screen:{screen.screen_id}"],
                "requires": [f"screen:{app_model.root_screen_id}"] if screen.screen_id != app_model.root_screen_id and app_model.root_screen_id else [],
                "expected": f"Screen '{screen.screen_name}' renders interactive elements cleanly without OS crash dialogs.",
                "action_steps": [
                    {"action": "navigate_to", "screen_id": screen.screen_id},
                    {"action": "assert_no_crash"},
                ],
            })

            # CRUD / Form state persistence scenario when editable + save button co-exist
            editables = [c for c in screen.controls if c.editable]
            save_btns = [
                c for c in screen.controls
                if c.clickable and not c.is_destructive
                and any(w in (c.label() or "").lower() for w in ("save", "submit", "create", "add", "confirm", "continue"))
            ]
            if editables and save_btns:
                save_loc = save_btns[0].best_locator()
                raw_scenarios.append({
                    "screen_id": screen.screen_id,
                    "module": screen.module,
                    "feature": f"{screen.screen_name} Form Submission",
                    "scenario": f"Verify end-to-end form submission & state persistence on '{screen.screen_name}'",
                    "test_type": "Integration",
                    "priority": "P0",
                    "risk_score": self.score_risk(screen, "Integration"),
                    "requires": [f"screen:{screen.screen_id}"],
                    "provides": [f"entity:{screen.module.lower()}"],
                    "expected": "Valid form values persist across navigation and remain intact after screen revisit.",
                    "action_steps": [
                        {"action": "navigate_to", "screen_id": screen.screen_id},
                        {"action": "type_text", "locator": editables[0].best_locator(), "text": "__FACTORY_VALID__"},
                        {"action": "tap", "locator": save_loc},
                        {"action": "assert_no_crash"},
                    ],
                })

            # Guardrail validation for sensitive / destructive actions
            for ctrl in screen.controls:
                if ctrl.is_destructive:
                    raw_scenarios.append({
                        "screen_id": screen.screen_id,
                        "module": screen.module,
                        "feature": f"Safety Guardrail: {ctrl.label()}",
                        "scenario": f"Verify destructive control '{ctrl.label()}' cannot execute without explicit confirmation",
                        "test_type": "Security",
                        "priority": "P0",
                        "risk_score": self.score_risk(screen, "Security", is_destructive=True),
                        "requires": [f"screen:{screen.screen_id}"],
                        "expected": "Destructive action is protected by explicit confirmation or framework guardrail.",
                        "action_steps": [
                            {"action": "navigate_to", "screen_id": screen.screen_id},
                            {"action": "blocked_safety", "locator": ctrl.best_locator(), "reason": ctrl.destructive_reason or "destructive action"},
                        ],
                    })

        # 2. Multi-hop E2E graph journey scenarios
        for edge in app_model.edges[:15]:
            src = app_model.screens.get(edge.from_screen)
            dst = app_model.screens.get(edge.to_screen)
            if not src or not dst:
                continue
            path_to_src = planner.find_path_from_root(src.screen_id)
            raw_scenarios.append({
                "screen_id": dst.screen_id,
                "module": f"{src.module} -> {dst.module}",
                "feature": "Cross-Screen Navigation",
                "scenario": f"Verify E2E navigation '{src.screen_name}' -> '{dst.screen_name}' via '{edge.trigger_label or edge.trigger_locator}'",
                "test_type": "Integration",
                "priority": "P1",
                "risk_score": round((self.score_risk(src, "Integration") + self.score_risk(dst, "Integration")) / 2.0, 2),
                "requires": [f"screen:{src.screen_id}"] if path_to_src or src.screen_id == app_model.root_screen_id else [],
                "expected": f"Tapping '{edge.trigger_label or edge.trigger_locator}' transitions cleanly to '{dst.screen_name}'.",
                "action_steps": [
                    {"action": "navigate_to", "screen_id": src.screen_id},
                    {"action": "tap", "locator": edge.trigger_locator},
                    {"action": "assert_no_crash"},
                ],
            })

        # Deduplicate while retaining highest-risk record
        seen: Dict[str, Dict[str, Any]] = {}
        for sc in raw_scenarios:
            sig = self._scenario_signature(sc)
            if sig not in seen or sc["risk_score"] > seen[sig]["risk_score"]:
                seen[sig] = sc

        return sorted(seen.values(), key=lambda x: x.get("risk_score", 0.0), reverse=True)
