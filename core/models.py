# -*- coding: utf-8 -*-
"""
core/models.py
Canonical, app-independent data models shared across all 5 framework components:
Self-Locator, Explorer/AI Reasoner, Test Case Writer, Test Executor, and Report Generator.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional, Tuple


@dataclass
class UIControl:
    control_id: str
    screen_id: str
    resource_id: str = ""
    content_desc: str = ""
    text: str = ""
    hint: str = ""
    class_name: str = ""
    bounds: str = ""
    center: Tuple[int, int] = (0, 0)
    width: int = 0
    height: int = 0
    clickable: bool = False
    editable: bool = False
    scrollable: bool = False
    checkable: bool = False
    password: bool = False
    enabled: bool = True
    semantic_role: str = "element"  # button, input, toggle, tab, checkbox, menu_item, text, container
    is_destructive: bool = False
    destructive_reason: str = ""

    def best_locator(self) -> str:
        """Returns the highest-priority stable locator identifier."""
        if self.resource_id:
            return self.resource_id
        if self.content_desc:
            return self.content_desc
        if self.text:
            return self.text
        if self.hint:
            return self.hint
        return self.control_id

    def label(self) -> str:
        return (self.text or self.content_desc or self.hint or self.resource_id.split("/")[-1] or self.control_id).strip()

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["center"] = list(self.center)
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UIControl":
        d = dict(data)
        c = d.get("center", [0, 0])
        d["center"] = (int(c[0]), int(c[1])) if isinstance(c, (list, tuple)) and len(c) == 2 else (0, 0)
        return cls(**d)


@dataclass
class ScreenNode:
    screen_id: str
    fingerprint: str
    module: str = "General"
    screen_name: str = "Unknown Screen"
    screen_role: str = "content"  # auth, otp, pin, onboarding, permission, dashboard, form, list, settings, dialog
    is_sensitive: bool = False
    activity: str = ""
    summary: str = ""
    controls: List[UIControl] = field(default_factory=list)
    texts: List[str] = field(default_factory=list)
    xml_path: str = ""
    screenshot_path: str = ""
    element_count: int = 0
    interactive_count: int = 0
    visited_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "screen_id": self.screen_id,
            "fingerprint": self.fingerprint,
            "module": self.module,
            "screen_name": self.screen_name,
            "screen_role": self.screen_role,
            "is_sensitive": self.is_sensitive,
            "activity": self.activity,
            "summary": self.summary,
            "controls": [c.to_dict() for c in self.controls],
            "texts": self.texts,
            "xml_path": self.xml_path,
            "screenshot_path": self.screenshot_path,
            "element_count": self.element_count,
            "interactive_count": self.interactive_count,
            "visited_at": self.visited_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScreenNode":
        d = dict(data)
        d["controls"] = [UIControl.from_dict(c) for c in d.get("controls", [])]
        return cls(**d)


@dataclass
class NavigationEdge:
    from_screen: str
    to_screen: str
    trigger_locator: str
    trigger_label: str = ""
    action_type: str = "tap"  # tap, back, scroll, auth_submit

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NavigationEdge":
        return cls(**data)


@dataclass
class UserInputRequirement:
    field_key: str  # mobile_number, otp, pin, password, email, username, permission, custom_text
    prompt_label: str
    sensitive: bool = False
    control_locator: str = ""
    screen_id: str = ""
    input_mode: str = "text"  # text, keypad, permission_dialog

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AppModel:
    package_name: str
    app_name: str = ""
    launch_activity: str = ""
    device_info: Dict[str, Any] = field(default_factory=dict)
    root_screen_id: str = ""
    screens: Dict[str, ScreenNode] = field(default_factory=dict)
    edges: List[NavigationEdge] = field(default_factory=list)
    user_inputs_detected: List[Dict[str, Any]] = field(default_factory=list)
    exploration_timestamp: str = ""
    exploration_stats: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "package_name": self.package_name,
            "app_name": self.app_name or self.package_name,
            "launch_activity": self.launch_activity,
            "device_info": self.device_info,
            "root_screen_id": self.root_screen_id,
            "screens": {k: v.to_dict() for k, v in self.screens.items()},
            "edges": [e.to_dict() for e in self.edges],
            "user_inputs_detected": self.user_inputs_detected,
            "exploration_timestamp": self.exploration_timestamp,
            "exploration_stats": self.exploration_stats,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AppModel":
        screens = {k: ScreenNode.from_dict(v) for k, v in data.get("screens", {}).items()}
        edges = [NavigationEdge.from_dict(e) for e in data.get("edges", [])]
        return cls(
            package_name=data["package_name"],
            app_name=data.get("app_name", data["package_name"]),
            launch_activity=data.get("launch_activity", ""),
            device_info=data.get("device_info", {}),
            root_screen_id=data.get("root_screen_id", ""),
            screens=screens,
            edges=edges,
            user_inputs_detected=data.get("user_inputs_detected", []),
            exploration_timestamp=data.get("exploration_timestamp", ""),
            exploration_stats=data.get("exploration_stats", {}),
        )
