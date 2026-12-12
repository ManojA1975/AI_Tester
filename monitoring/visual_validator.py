# -*- coding: utf-8 -*-
"""
monitoring/visual_validator.py
Perceptual screenshot diffing with ignore-region masking (status bar/dynamic areas),
visual diff highlighting via Pillow, and XML geometry layout defect checking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

try:
    from PIL import Image, ImageChops, ImageDraw
except ImportError:  # pragma: no cover
    Image = None
    ImageChops = None
    ImageDraw = None


@dataclass
class VisualDiffResult:
    matched: bool
    diff_pct: float
    mean_pixel_delta: float
    size_matched: bool
    baseline_size: Tuple[int, int]
    current_size: Tuple[int, int]
    diff_image_path: str = ""
    details: str = ""


class VisualValidator:
    """Compares UI screenshots pixel-by-pixel with tolerance and ignore masks."""

    def __init__(self, max_diff_pct: float = 1.5, pixel_channel_tolerance: int = 12):
        self.max_diff_pct = max_diff_pct
        self.pixel_channel_tolerance = pixel_channel_tolerance

    def compare_screenshots(
        self,
        baseline_path: Path,
        current_path: Path,
        ignore_boxes: Sequence[Tuple[int, int, int, int]] = (),
        diff_output_path: Optional[Path] = None,
    ) -> VisualDiffResult:
        if Image is None or ImageChops is None:
            return VisualDiffResult(False, 100.0, 255.0, False, (0, 0), (0, 0), details="Pillow not installed.")
        if not baseline_path.exists() or not current_path.exists():
            return VisualDiffResult(False, 100.0, 255.0, False, (0, 0), (0, 0), details="Missing baseline or current image file.")

        with Image.open(baseline_path).convert("RGB") as base_img, Image.open(current_path).convert("RGB") as cur_img:
            b_size = base_img.size
            c_size = cur_img.size
            if b_size != c_size:
                cur_cmp = cur_img.resize(b_size)
                size_ok = False
            else:
                cur_cmp = cur_img
                size_ok = True

            base_work = base_img.copy()
            cur_work = cur_cmp.copy()

            # Neutralize ignored dynamic regions (e.g., clock/status bar, live tickers)
            if ignore_boxes and ImageDraw is not None:
                d_base = ImageDraw.Draw(base_work)
                d_cur = ImageDraw.Draw(cur_work)
                for box in ignore_boxes:
                    d_base.rectangle(box, fill=(0, 0, 0))
                    d_cur.rectangle(box, fill=(0, 0, 0))

            diff = ImageChops.difference(base_work, cur_work)
            diff_bytes = diff.tobytes()
            total_pixels = b_size[0] * b_size[1]
            changed_pixels = 0
            sum_delta = 0

            tol = self.pixel_channel_tolerance
            for i in range(0, len(diff_bytes), 3):
                r, g, b = diff_bytes[i], diff_bytes[i + 1], diff_bytes[i + 2]
                max_c = max(r, g, b)
                sum_delta += (r + g + b)
                if max_c > tol:
                    changed_pixels += 1

            diff_pct = round((changed_pixels / max(1, total_pixels)) * 100.0, 3)
            mean_delta = round(sum_delta / max(1, total_pixels * 3), 3)

            diff_out_str = ""
            if diff_output_path is not None:
                diff_output_path.parent.mkdir(parents=True, exist_ok=True)
                diff.save(diff_output_path)
                diff_out_str = str(diff_output_path)

            matched = size_ok and diff_pct <= self.max_diff_pct
            details = (
                f"Visual match ({diff_pct}% pixels changed <= {self.max_diff_pct}%)."
                if matched
                else f"Visual regression: {diff_pct}% pixels changed (size_matched={size_ok})."
            )
            return VisualDiffResult(
                matched=matched,
                diff_pct=diff_pct,
                mean_pixel_delta=mean_delta,
                size_matched=size_ok,
                baseline_size=b_size,
                current_size=c_size,
                diff_image_path=diff_out_str,
                details=details,
            )
