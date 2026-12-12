# -*- coding: utf-8 -*-
"""
monitoring/accessibility_checker.py
WCAG / Android Material Accessibility Auditor checking touch targets, TalkBack labels,
duplicate labels, overlapping interactive bounds, off-screen clipping, and text contrast.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

from core.models import UIControl
from core.self_locator import SelfLocator


@dataclass
class AccessibilityIssue:
    rule_id: str
    severity: str  # HIGH, MEDIUM, LOW
    control_id: str
    label: str
    details: str


class AccessibilityChecker:
    """Comprehensive mobile accessibility compliance auditor."""

    def __init__(self, min_touch_px: int = 44, screen_width: int = 1080, screen_height: int = 2400):
        self.min_touch_px = min_touch_px
        self.screen_width = screen_width
        self.screen_height = screen_height

    @staticmethod
    def _relative_luminance(rgb: Tuple[int, int, int]) -> float:
        def chan(v: int) -> float:
            s = v / 255.0
            return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
        r, g, b = rgb
        return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b)

    @classmethod
    def contrast_ratio(cls, rgb1: Tuple[int, int, int], rgb2: Tuple[int, int, int]) -> float:
        l1 = cls._relative_luminance(rgb1)
        l2 = cls._relative_luminance(rgb2)
        hi, lo = max(l1, l2), min(l1, l2)
        return round((hi + 0.05) / (lo + 0.05), 2)

    def check_controls(self, controls: List[UIControl]) -> Dict[str, Any]:
        issues: List[AccessibilityIssue] = []
        clickable = [c for c in controls if c.clickable and c.enabled]
        seen_labels: Dict[str, str] = {}
        clickable_boxes: List[Tuple[UIControl, Tuple[int, int, int, int]]] = []

        for ctrl in clickable:
            lbl = (ctrl.text or ctrl.content_desc or ctrl.hint or "").strip()

            # 1. TalkBack label check
            if not lbl:
                issues.append(AccessibilityIssue(
                    "WCAG-1.1.1-LABEL", "HIGH", ctrl.control_id, ctrl.resource_id or ctrl.control_id,
                    "Interactive clickable element has no text, content-desc, or hint for screen readers.",
                ))
            else:
                norm_lbl = lbl.lower()
                if norm_lbl in seen_labels and not ctrl.resource_id:
                    issues.append(AccessibilityIssue(
                        "WCAG-2.4.4-DUP-LABEL", "LOW", ctrl.control_id, lbl,
                        f"Duplicate accessible label '{lbl}' shared with '{seen_labels[norm_lbl]}' without distinct resource-id.",
                    ))
                else:
                    seen_labels[norm_lbl] = ctrl.control_id

            # 2. Touch target size check
            if ctrl.width > 0 and ctrl.height > 0 and (ctrl.width < self.min_touch_px or ctrl.height < self.min_touch_px):
                issues.append(AccessibilityIssue(
                    "MATERIAL-TOUCH-TARGET", "HIGH", ctrl.control_id, lbl or ctrl.control_id,
                    f"Touch target {ctrl.width}x{ctrl.height}px is below minimum {self.min_touch_px}px.",
                ))

            # 3. Bounds clipping & overlap preparation
            x1, y1, x2, y2 = SelfLocator.parse_bounds(ctrl.bounds)
            if x2 > x1 and y2 > y1:
                if x1 < 0 or y1 < 0 or x2 > self.screen_width or y2 > self.screen_height:
                    issues.append(AccessibilityIssue(
                        "LAYOUT-OFFSCREEN", "MEDIUM", ctrl.control_id, lbl or ctrl.control_id,
                        f"Interactive control bounds [{x1},{y1}][{x2},{y2}] clip outside {self.screen_width}x{self.screen_height}.",
                    ))
                clickable_boxes.append((ctrl, (x1, y1, x2, y2)))

        # 4. Pairwise overlap check among distinct non-nested interactive controls
        for i in range(len(clickable_boxes)):
            c1, (ax1, ay1, ax2, ay2) = clickable_boxes[i]
            area1 = max(1, (ax2 - ax1) * (ay2 - ay1))
            for j in range(i + 1, len(clickable_boxes)):
                c2, (bx1, by1, bx2, by2) = clickable_boxes[j]
                ix1, iy1 = max(ax1, bx1), max(ay1, by1)
                ix2, iy2 = min(ax2, bx2), min(ay2, by2)
                if ix2 > ix1 and iy2 > iy1:
                    inter = (ix2 - ix1) * (iy2 - iy1)
                    area2 = max(1, (bx2 - bx1) * (by2 - by1))
                    # Ignore true parent-child containment (near 100% of smaller box); flag partial collisions
                    overlap_ratio = inter / min(area1, area2)
                    if 0.15 < overlap_ratio < 0.90:
                        issues.append(AccessibilityIssue(
                            "LAYOUT-OVERLAP", "MEDIUM", f"{c1.control_id}+{c2.control_id}",
                            f"{c1.label()} / {c2.label()}",
                            f"Interactive controls partially overlap ({overlap_ratio * 100:.0f}%).",
                        ))

        return {
            "passed": not any(i.severity == "HIGH" for i in issues),
            "interactive_audited": len(clickable),
            "issue_count": len(issues),
            "issues": issues,
        }

    def estimate_screenshot_contrast(self, screenshot_path: Path, bounds: str) -> Optional[float]:
        """Estimates foreground/background contrast ratio inside a control's crop using Pillow."""
        if Image is None or not screenshot_path.exists():
            return None
        x1, y1, x2, y2 = SelfLocator.parse_bounds(bounds)
        if x2 <= x1 or y2 <= y1:
            return None
        with Image.open(screenshot_path).convert("RGB") as img:
            crop = img.crop((max(0, x1), max(0, y1), min(img.width, x2), min(img.height, y2)))
            pixels = list(crop.getdata())
        if len(pixels) < 2:
            return None
        by_lum = sorted(pixels, key=self._relative_luminance)
        darkest = by_lum[max(0, len(by_lum) // 20)]
        lightest = by_lum[min(len(by_lum) - 1, (len(by_lum) * 19) // 20)]
        return self.contrast_ratio(darkest, lightest)
