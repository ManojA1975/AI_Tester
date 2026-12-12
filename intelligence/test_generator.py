# -*- coding: utf-8 -*-
"""
intelligence/test_generator.py
Unified Test Intelligence Orchestrator combining ScenarioEngine, EdgeCaseEngine,
DependencyAnalyzer, StateManager, and TestDataFactory into a single executable TestPlan.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from core.ai_reasoner import AIReasoner
from core.models import AppModel
from .dependency_analyzer import DependencyAnalyzer, DependencyPlan
from .edge_case_engine import EdgeCase, EdgeCaseEngine
from .scenario_engine import ScenarioEngine
from .state_manager import StateManager
from .test_data_factory import TestDataFactory


@dataclass
class GeneratedPlan:
    package_name: str
    app_name: str
    test_cases: List[Dict[str, Any]]
    dependency_plan: DependencyPlan
    edge_cases_included: int
    coverage_metrics: Dict[str, Any] = field(default_factory=dict)


class IntelligentTestGenerator:
    """
    Produces dependency-ordered, data-hydrated, deduplicated test plans combining
    functional journeys, edge cases, and impact-based incremental selection.
    """

    __test__ = False

    def __init__(
        self,
        app_model: AppModel,
        ai_reasoner: Optional[AIReasoner] = None,
        seed: int = 42,
    ):
        self.app_model = app_model
        self.ai = ai_reasoner or AIReasoner(provider="local")
        self.data_factory = TestDataFactory(seed=seed)
        self.scenario_engine = ScenarioEngine(ai_reasoner=self.ai)
        self.edge_engine = EdgeCaseEngine(data_factory=self.data_factory)
        self.dep_analyzer = DependencyAnalyzer(app_model=app_model)
        self.state_manager = StateManager(app_model=app_model)

    def _hydrate_steps(self, steps: List[Dict[str, Any]], screen_id: str) -> List[Dict[str, Any]]:
        screen = self.app_model.screens.get(screen_id)
        control_lookup = {c.best_locator(): c for c in (screen.controls if screen else [])}
        hydrated: List[Dict[str, Any]] = []
        for st in steps:
            copy_step = dict(st)
            if copy_step.get("action") == "type_text" and copy_step.get("text") == "__FACTORY_VALID__":
                ctrl = control_lookup.get(copy_step.get("locator", ""))
                bundle = self.data_factory.build_bundle(ctrl or copy_step.get("locator", "input"))
                copy_step["text"] = str(bundle.valid)
            hydrated.append(copy_step)
        return hydrated

    def _edge_to_test_case(self, edge: EdgeCase, idx: int, prefix: str) -> Dict[str, Any]:
        steps: List[Dict[str, Any]] = [{"action": "navigate_to", "screen_id": edge.target_screen}]
        if isinstance(edge.payload, dict) and edge.payload.get("action") == "rapid_double_tap":
            steps.extend([
                {"action": "tap", "locator": edge.target_control},
                {"action": "tap", "locator": edge.target_control},
            ])
        else:
            steps.append({"action": "type_text", "locator": edge.target_control, "text": str(edge.payload)})
        steps.append({"action": "assert_no_crash"})

        test_type_map = {
            "security": "Security",
            "concurrency": "Integration",
            "precision": "Negative",
            "boundary": "Negative",
            "null_empty": "Negative",
            "unicode": "Compatibility",
        }
        priority = "P0" if edge.severity == "CRITICAL" else ("P1" if edge.severity == "HIGH" else "P2")
        return {
            "Test Case ID": f"{prefix}-INT-{idx:03d}",
            "Module": (self.app_model.screens.get(edge.target_screen).module if edge.target_screen in self.app_model.screens else "General"),
            "Sub-Feature": f"Edge Case ({edge.category})",
            "Screen ID": edge.target_screen,
            "Test Scenario": edge.rationale,
            "Test Steps": f"1. Navigate to {edge.target_screen}\n2. Apply edge payload to {edge.target_control}\n3. Verify stability",
            "Test Data": str(edge.payload),
            "Expected Result": edge.expected_behavior,
            "Actual Result": "Not executed",
            "Execution Status": "NOT RUN",
            "Test Type": test_type_map.get(edge.category, "Negative"),
            "Priority": priority,
            "risk_score": edge.risk_score,
            "requires": [f"screen:{edge.target_screen}"],
            "provides": [],
            "action_steps": steps,
        }

    def generate_plan(
        self,
        include_edge_cases: bool = True,
        max_edge_cases: int = 30,
        changed_targets: Optional[Set[str]] = None,
    ) -> GeneratedPlan:
        prefix = "".join(c for c in (self.app_model.app_name or self.app_model.package_name).upper() if c.isalnum())[:4] or "APP"
        scenarios = self.scenario_engine.synthesize(self.app_model)
        cases: List[Dict[str, Any]] = []

        for idx, sc in enumerate(scenarios, 1):
            hydrated_steps = self._hydrate_steps(sc.get("action_steps", []), sc.get("screen_id", ""))
            cases.append({
                "Test Case ID": f"{prefix}-INT-{idx:03d}",
                "Module": sc.get("module", "General"),
                "Sub-Feature": sc.get("feature", sc.get("screen_id", "")),
                "Screen ID": sc.get("screen_id", ""),
                "Test Scenario": sc["scenario"],
                "Test Steps": "\n".join(f"{i}. {s.get('action')} ({s.get('locator') or s.get('screen_id') or ''})".strip() for i, s in enumerate(hydrated_steps, 1)),
                "Test Data": sc.get("test_data", "Generated by TestDataFactory"),
                "Expected Result": sc["expected"],
                "Actual Result": "Not executed",
                "Execution Status": "NOT RUN",
                "Test Type": sc.get("test_type", "Functional"),
                "Priority": sc.get("priority", "P1"),
                "risk_score": sc.get("risk_score", 5.0),
                "requires": sc.get("requires", []),
                "provides": sc.get("provides", []),
                "action_steps": hydrated_steps,
            })

        edges_added = 0
        if include_edge_cases:
            edge_cases = self.edge_engine.generate_for_app(self.app_model, max_cases=max_edge_cases)
            start_i = len(cases) + 1
            for offset, ec in enumerate(edge_cases):
                cases.append(self._edge_to_test_case(ec, start_i + offset, prefix))
            edges_added = len(edge_cases)

        dep_plan = self.dep_analyzer.analyze_test_dependencies(cases)
        order_lookup = {tid: pos for pos, tid in enumerate(dep_plan.ordered_ids)}
        cases.sort(key=lambda c: order_lookup.get(c["Test Case ID"], 999999))

        if changed_targets:
            impacted = set(self.dep_analyzer.impact_analysis(changed_targets, cases))
            cases = [c for c in cases if c["Test Case ID"] in impacted]

        covered_screens = {c.get("Screen ID") for c in cases if c.get("Screen ID")}
        total_screens = len(self.app_model.screens) or 1
        metrics = {
            "total_cases": len(cases),
            "screen_coverage_pct": round(len(covered_screens) / total_screens * 100.0, 2),
            "cycles_detected": len(dep_plan.cycles),
            "critical_path_len": len(dep_plan.critical_path),
        }
        return GeneratedPlan(
            package_name=self.app_model.package_name,
            app_name=self.app_model.app_name or self.app_model.package_name,
            test_cases=cases,
            dependency_plan=dep_plan,
            edge_cases_included=edges_added,
            coverage_metrics=metrics,
        )
