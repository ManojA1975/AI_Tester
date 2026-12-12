# -*- coding: utf-8 -*-
"""
intelligence/dependency_analyzer.py
DAG dependency analyzer for AppModel navigation graphs and test suite prerequisites.
Implements Kahn topological ordering, Tarjan SCC cycle detection, impact analysis,
and critical path estimation.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from core.models import AppModel


@dataclass
class DependencyPlan:
    ordered_ids: List[str]
    cycles: List[List[str]] = field(default_factory=list)
    missing_dependencies: Dict[str, List[str]] = field(default_factory=dict)
    depths: Dict[str, int] = field(default_factory=dict)
    critical_path: List[str] = field(default_factory=list)


class DependencyAnalyzer:
    """Builds and analyzes test-case and screen dependency graphs."""

    def __init__(self, app_model: Optional[AppModel] = None):
        self.app_model = app_model

    @staticmethod
    def find_strongly_connected_components(adj: Dict[str, List[str]]) -> List[List[str]]:
        """Tarjan's algorithm returning SCCs; components with len > 1 or self-loops indicate cycles."""
        index = 0
        indices: Dict[str, int] = {}
        lowlink: Dict[str, int] = {}
        stack: List[str] = []
        on_stack: Set[str] = set()
        sccs: List[List[str]] = []

        def strongconnect(node: str) -> None:
            nonlocal index
            indices[node] = index
            lowlink[node] = index
            index += 1
            stack.append(node)
            on_stack.add(node)

            for nxt in adj.get(node, []):
                if nxt not in indices:
                    strongconnect(nxt)
                    lowlink[node] = min(lowlink[node], lowlink[nxt])
                elif nxt in on_stack:
                    lowlink[node] = min(lowlink[node], indices[nxt])

            if lowlink[node] == indices[node]:
                comp: List[str] = []
                while True:
                    w = stack.pop()
                    on_stack.remove(w)
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1 or node in adj.get(node, []):
                    sccs.append(comp)

        all_nodes = set(adj.keys())
        for targets in adj.values():
            all_nodes.update(targets)
        for n in sorted(all_nodes):
            if n not in indices:
                strongconnect(n)
        return sccs

    def analyze_test_dependencies(self, test_cases: List[Dict[str, Any]]) -> DependencyPlan:
        """
        Orders test cases topologically using explicit 'depends_on', 'requires'/'provides' tokens,
        and AppModel screen depth (auth/root screens run before deeper mutations).
        """
        id_map: Dict[str, Dict[str, Any]] = {}
        provides_index: Dict[str, str] = {}
        screen_depth = self._compute_screen_depths()

        for tc in test_cases:
            tid = str(tc.get("Test Case ID") or tc.get("test_case_id") or "")
            if not tid:
                continue
            id_map[tid] = tc
            for cap in tc.get("provides", []):
                provides_index[str(cap)] = tid

        adj: Dict[str, List[str]] = defaultdict(list)
        indegree: Dict[str, int] = {tid: 0 for tid in id_map}
        missing: Dict[str, List[str]] = defaultdict(list)

        for tid, tc in id_map.items():
            deps: Set[str] = set(str(d) for d in tc.get("depends_on", []))
            for req in tc.get("requires", []):
                provider = provides_index.get(str(req))
                if provider and provider != tid:
                    deps.add(provider)
                elif not provider:
                    missing[tid].append(str(req))

            for dep in sorted(deps):
                if dep not in id_map:
                    missing[tid].append(dep)
                    continue
                if tid not in adj[dep]:
                    adj[dep].append(tid)
                    indegree[tid] += 1

        cycles = self.find_strongly_connected_components(adj)

        # Priority + screen depth tie-breaking min-heap for deterministic Kahn topological sort
        priority_rank = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}

        def sort_key(tid: str) -> Tuple[int, int, str]:
            tc = id_map[tid]
            pr = priority_rank.get(str(tc.get("Priority", "P1")).upper(), 2)
            sd = screen_depth.get(str(tc.get("Screen ID", "")), 99)
            return (pr, sd, tid)

        heap: List[Tuple[Tuple[int, int, str], str]] = []
        for tid, deg in indegree.items():
            if deg == 0:
                heapq.heappush(heap, (sort_key(tid), tid))

        ordered: List[str] = []
        depth_map: Dict[str, int] = {tid: 0 for tid in id_map}
        parent_map: Dict[str, Optional[str]] = {tid: None for tid in id_map}

        while heap:
            _, cur = heapq.heappop(heap)
            ordered.append(cur)
            for nxt in adj.get(cur, []):
                if depth_map[cur] + 1 > depth_map[nxt]:
                    depth_map[nxt] = depth_map[cur] + 1
                    parent_map[nxt] = cur
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    heapq.heappush(heap, (sort_key(nxt), nxt))

        # Break remaining cycle nodes deterministically if cycles exist
        if len(ordered) < len(id_map):
            remaining = sorted([tid for tid in id_map if tid not in ordered], key=sort_key)
            ordered.extend(remaining)

        critical_path: List[str] = []
        if depth_map:
            end_node = max(depth_map, key=lambda k: depth_map[k])
            cur_ptr: Optional[str] = end_node
            seen: Set[str] = set()
            while cur_ptr and cur_ptr not in seen:
                seen.add(cur_ptr)
                critical_path.append(cur_ptr)
                cur_ptr = parent_map.get(cur_ptr)
            critical_path.reverse()

        return DependencyPlan(
            ordered_ids=ordered,
            cycles=cycles,
            missing_dependencies=dict(missing),
            depths=depth_map,
            critical_path=critical_path,
        )

    def _compute_screen_depths(self) -> Dict[str, int]:
        if not self.app_model or not self.app_model.root_screen_id:
            return {}
        depths: Dict[str, int] = {self.app_model.root_screen_id: 0}
        queue = [self.app_model.root_screen_id]
        adj: Dict[str, List[str]] = defaultdict(list)
        for edge in self.app_model.edges:
            adj[edge.from_screen].append(edge.to_screen)
        idx = 0
        while idx < len(queue):
            cur = queue[idx]
            idx += 1
            for nxt in adj.get(cur, []):
                if nxt not in depths:
                    depths[nxt] = depths[cur] + 1
                    queue.append(nxt)
        return depths

    def impact_analysis(self, changed_screens_or_modules: Set[str], test_cases: List[Dict[str, Any]]) -> List[str]:
        """Returns all test IDs directly or transitively affected by changes in given screens/modules."""
        plan = self.analyze_test_dependencies(test_cases)
        direct: Set[str] = set()
        dependents: Dict[str, Set[str]] = defaultdict(set)

        for tc in test_cases:
            tid = str(tc.get("Test Case ID") or tc.get("test_case_id") or "")
            if not tid:
                continue
            sid = str(tc.get("Screen ID", ""))
            mod = str(tc.get("Module", ""))
            if sid in changed_screens_or_modules or mod in changed_screens_or_modules:
                direct.add(tid)
            for dep in tc.get("depends_on", []):
                dependents[str(dep)].add(tid)

        affected = set(direct)
        stack = list(direct)
        while stack:
            cur = stack.pop()
            for nxt in dependents.get(cur, set()):
                if nxt not in affected:
                    affected.add(nxt)
                    stack.append(nxt)

        return [tid for tid in plan.ordered_ids if tid in affected]
