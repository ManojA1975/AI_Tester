# -*- coding: utf-8 -*-
"""
core/navigation_planner.py
Graph-based BFS Navigation Planner over any discovered AppModel.
Computes shortest step-by-step action sequences between any two discovered screens.
"""

from collections import deque
from typing import List, Dict, Optional
from .models import AppModel, NavigationEdge


class NavigationPlanner:
    def __init__(self, app_model: AppModel):
        self.model = app_model
        self.adj: Dict[str, List[NavigationEdge]] = {}
        for edge in app_model.edges:
            self.adj.setdefault(edge.from_screen, []).append(edge)

    def find_path(self, start_screen: str, target_screen: str) -> Optional[List[NavigationEdge]]:
        """Returns shortest edge list from start_screen to target_screen, or None if unreachable."""
        if start_screen == target_screen:
            return []
        visited = {start_screen}
        queue = deque([(start_screen, [])])
        while queue:
            curr, path = queue.popleft()
            for edge in self.adj.get(curr, []):
                nxt = edge.to_screen
                new_path = path + [edge]
                if nxt == target_screen:
                    return new_path
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append((nxt, new_path))
        return None

    def find_path_from_root(self, target_screen: str) -> List[NavigationEdge]:
        """Finds shortest path from app's root screen (or any authenticated anchor) to target."""
        if not self.model.root_screen_id:
            return []
        return self.find_path(self.model.root_screen_id, target_screen) or []
