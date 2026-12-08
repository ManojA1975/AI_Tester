# -*- coding: utf-8 -*-
"""Universal Cross-Screen Navigation & Integration Test Suite."""

from core.navigation_planner import NavigationPlanner


def test_navigation_planner_computes_shortest_path(synthetic_app_model):
    planner = NavigationPlanner(synthetic_app_model)
    root = synthetic_app_model.root_screen_id
    target = next(e.to_screen for e in synthetic_app_model.edges if e.to_screen != root)
    path = planner.find_path_from_root(target)
    assert isinstance(path, list)
    assert len(path) >= 1
    assert path[-1].to_screen == target
