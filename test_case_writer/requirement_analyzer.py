# -*- coding: utf-8 -*-
"""
test_case_writer/requirement_analyzer.py
Universal Requirement Analyzer.
Extracts modules, screens, interactive controls, input forms, security-sensitive views,
and end-to-end journeys directly from a discovered AppModel (or optional Markdown spec).
"""

import re
from pathlib import Path
from typing import List, Dict, Any, Optional

from core.models import AppModel, ScreenNode


class RequirementAnalyzer:
    def __init__(self, app_model: Optional[AppModel] = None, doc_path: Optional[Path] = None):
        self.app_model = app_model
        self.doc_path = doc_path

    def analyze_app_model(self, model: Optional[AppModel] = None) -> Dict[str, Any]:
        """Extracts structured QA requirements directly from discovered live AppModel."""
        m = model or self.app_model
        if m is None:
            return {"modules": {}, "screens": [], "forms": [], "sensitive_screens": [], "total_controls": 0}

        modules: Dict[str, List[str]] = {}
        forms: List[Dict[str, Any]] = []
        sensitive_screens: List[str] = []
        screen_reqs: List[Dict[str, Any]] = []

        for sid, snode in m.screens.items():
            modules.setdefault(snode.module, []).append(sid)
            if snode.is_sensitive:
                sensitive_screens.append(sid)

            editable_controls = [c for c in snode.controls if c.editable]
            clickable_controls = [c for c in snode.controls if c.clickable and not c.editable]
            destructive_controls = [c for c in snode.controls if c.is_destructive]
            scrollable_controls = [c for c in snode.controls if c.scrollable]

            if editable_controls:
                forms.append({
                    "screen_id": sid,
                    "screen_name": snode.screen_name,
                    "input_fields": [c.best_locator() for c in editable_controls],
                })

            screen_reqs.append({
                "screen_id": sid,
                "screen_name": snode.screen_name,
                "module": snode.module,
                "screen_role": snode.screen_role,
                "is_sensitive": snode.is_sensitive,
                "editable_count": len(editable_controls),
                "clickable_count": len(clickable_controls),
                "destructive_count": len(destructive_controls),
                "has_scrollable": len(scrollable_controls) > 0,
            })

        return {
            "package_name": m.package_name,
            "app_name": m.app_name,
            "modules": modules,
            "screens": screen_reqs,
            "forms": forms,
            "sensitive_screens": sensitive_screens,
            "edges_count": len(m.edges),
            "total_controls": sum(s.element_count for s in m.screens.values()),
        }

    def parse_markdown_spec(self, doc_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        """Optional fallback parser for custom requirement Markdown documents if supplied by user."""
        path = doc_path or self.doc_path
        if not path or not path.exists():
            return []

        content = path.read_text(encoding="utf-8")
        sections = []
        section_pattern = re.compile(r"##\s+(?:SECTION\s+)?(\d+)[:\.\s]+([^\n]+)", re.IGNORECASE)
        matches = list(section_pattern.finditer(content))

        for idx, match in enumerate(matches):
            sec_num = int(match.group(1))
            sec_title = match.group(2).strip()
            start_pos = match.end()
            end_pos = matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
            sec_body = content[start_pos:end_pos].strip()

            screen_ids = list(set(re.findall(r"\bSCR-[A-Z0-9\-]+\b", sec_body)))
            elements = list(set(re.findall(r"`([a-z0-9\-]+(?:-[a-z0-9\-]+)+)`", sec_body)))

            sections.append({
                "section_num": sec_num,
                "title": sec_title,
                "screen_ids": screen_ids,
                "elements": elements,
                "content_snippet": sec_body[:400],
            })
        return sections
