# -*- coding: utf-8 -*-
"""
execution_recovery/screenshot_annotator.py
Centralized, precision-first QA screenshot issue annotator.

Enforces strict rules:
1. Automatically identifies exact affected UI bounds from explicit bounds, XML
   hierarchy + failure context, or localized baseline visual diff.
2. Highlights only the affected area using a clear red rectangle.
3. Adds a red arrow pointing to the issue when helpful/necessary and space permits.
4. Preserves the original screenshot completely unchanged as a separate file.
5. Saves annotated output as a separate PNG in the evidence folder.
6. Uses clear filenames containing the Test Case ID.
7. Returns the annotated path so ExecutionEngine/ReportGenerator/ExcelHyperlinkManager
   update the Excel Evidence column with a clickable hyperlink to the annotated PNG.
8. Never marks PASS (or BLOCKED / NOT VERIFIED) screenshots unless force_annotate=True.
9. Never guesses or highlights unrelated UI areas; unclear locations stay unmarked.
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

try:
    from PIL import Image, ImageChops, ImageDraw
except ImportError:  # pragma: no cover
    Image = None
    ImageChops = None
    ImageDraw = None


BOUNDS_RE = re.compile(r"\[(\-?\d+),(\-?\d+)\]\[(\-?\d+),(\-?\d+)\]")
QUOTED_PHRASE_RE = re.compile(r"""['"]([^'"]{3,80})['"]""")
ERROR_CODE_RE = re.compile(r"\b(?:[A-Z][A-Z0-9]{2,}(?:_[A-Z0-9]{2,})+)\b")
CURRENCY_RE = re.compile(r"(?:₹|\$|€|£)\s?\d[\d,]*(?:\.\d+)?")
LOCATOR_FROM_MSG_RE = re.compile(
    r"(?:Element|Control|Input field)\s+['\"]([^'\"]{2,100})['\"]",
    re.IGNORECASE,
)

GENERIC_STOP_PHRASES = frozenset({
    "element",
    "screen",
    "button",
    "text",
    "true",
    "false",
    "android",
    "failed",
    "error",
    "not found",
    "missing",
    "unknown",
    "auto",
    "pass",
    "fail",
    "blocked",
})

KNOWN_RUNTIME_ISSUE_PHRASES = (
    "has stopped",
    "keeps stopping",
    "isn't responding",
    "app isn't responding",
    "close app",
    "this item no longer exists",
    "could not load",
    "something went wrong",
    "this action is not allowed",
    "feature not in plan",
    "0 out of 100",
    "try again",
)

RED_RGB = (235, 28, 36)
MIN_IMAGE_DIM = 32
MIN_CONFIDENCE = 0.80
MAX_BOX_AREA_RATIO = 0.78


@dataclass
class AnnotatedEvidence:
    test_case_id: str
    original_path: str
    annotated_path: str
    effective_path: str
    annotated: bool
    issue_bounds: Optional[Tuple[int, int, int, int]] = None
    arrow_drawn: bool = False
    confidence: float = 0.0
    match_source: str = "none"
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "test_case_id": self.test_case_id,
            "original_path": self.original_path,
            "annotated_path": self.annotated_path,
            "effective_path": self.effective_path,
            "annotated": self.annotated,
            "issue_bounds": list(self.issue_bounds) if self.issue_bounds else None,
            "arrow_drawn": self.arrow_drawn,
            "confidence": round(self.confidence, 3),
            "match_source": self.match_source,
            "reason": self.reason,
        }


@dataclass
class _CandidateMatch:
    bounds: Tuple[int, int, int, int]
    confidence: float
    source: str
    detail: str
    area_ratio: float


def _parse_bounds(
    bounds_val: Union[str, Sequence[int], None],
) -> Optional[Tuple[int, int, int, int]]:
    if bounds_val is None:
        return None
    if isinstance(bounds_val, str):
        m = BOUNDS_RE.search(bounds_val.strip())
        if not m:
            return None
        x1, y1, x2, y2 = (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)))
        return (x1, y1, x2, y2)
    if isinstance(bounds_val, (tuple, list)) and len(bounds_val) == 4:
        try:
            return (int(bounds_val[0]), int(bounds_val[1]), int(bounds_val[2]), int(bounds_val[3]))
        except (TypeError, ValueError):
            return None
    return None


def _sanitize_tcid(tcid: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", (tcid or "").strip()).strip("_.")
    return cleaned or "TC"


def _clamp_box(
    box: Tuple[int, int, int, int],
    img_w: int,
    img_h: int,
) -> Optional[Tuple[int, int, int, int]]:
    x1, y1, x2, y2 = box
    x1 = max(0, min(img_w - 1, x1))
    y1 = max(0, min(img_h - 1, y1))
    x2 = max(0, min(img_w - 1, x2))
    y2 = max(0, min(img_h - 1, y2))
    if x2 - x1 < 6 or y2 - y1 < 6:
        return None
    return (x1, y1, x2, y2)


def _contains_box(outer: Tuple[int, int, int, int], inner: Tuple[int, int, int, int]) -> bool:
    return outer[0] <= inner[0] and outer[1] <= inner[1] and outer[2] >= inner[2] and outer[3] >= inner[3]


class ScreenshotAnnotator:
    """Identifies high-confidence failing UI regions and writes red-box/arrow annotated PNG copies."""

    @staticmethod
    def build_annotated_path(
        original_path: Path,
        test_case_id: str,
        output_dir: Optional[Path] = None,
    ) -> Path:
        tcid_clean = _sanitize_tcid(test_case_id)
        target_dir = Path(output_dir) if output_dir else original_path.parent
        stem = original_path.stem
        if stem.lower().endswith("_annotated"):
            filename = f"{stem}.png"
        elif stem.lower().startswith(f"{tcid_clean.lower()}_") or stem.lower() == tcid_clean.lower():
            filename = f"{stem}_annotated.png"
        else:
            filename = f"{tcid_clean}_{stem}_annotated.png"
        return target_dir / filename

    @staticmethod
    def _extract_xml_nodes(xml_text: str, img_w: int, img_h: int) -> List[Dict[str, Any]]:
        if not xml_text or "<" not in xml_text:
            return []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []

        screen_area = max(1, img_w * img_h)
        nodes: List[Dict[str, Any]] = []
        for elem in root.iter():
            # Support Android bounds="[x1,y1][x2,y2]" and iOS x/y/width/height fallback
            raw_bounds = elem.attrib.get("bounds", "")
            box = _parse_bounds(raw_bounds)
            if box is None and {"x", "y", "width", "height"}.issubset(elem.attrib.keys()):
                try:
                    x = int(float(elem.attrib["x"]))
                    y = int(float(elem.attrib["y"]))
                    w = int(float(elem.attrib["width"]))
                    h = int(float(elem.attrib["height"]))
                    if w > 0 and h > 0:
                        box = (x, y, x + w, y + h)
                except ValueError:
                    box = None
            if box is None:
                continue

            raw_x1, raw_y1, raw_x2, raw_y2 = box
            offscreen = raw_x1 < 0 or raw_y1 < 0 or raw_x2 > img_w or raw_y2 > img_h
            clamped = _clamp_box(box, img_w, img_h)
            if clamped is None:
                continue

            w = clamped[2] - clamped[0]
            h = clamped[3] - clamped[1]
            area_ratio = (w * h) / screen_area

            text = (elem.attrib.get("text") or elem.attrib.get("value") or "").strip()
            desc = (elem.attrib.get("content-desc") or elem.attrib.get("label") or "").strip()
            res_id = (elem.attrib.get("resource-id") or elem.attrib.get("name") or "").strip()
            hint = (elem.attrib.get("hint") or elem.attrib.get("placeholderValue") or "").strip()
            cls_name = (elem.attrib.get("class") or elem.attrib.get("type") or elem.tag or "").strip()
            clickable = (elem.attrib.get("clickable") or "").lower() == "true"

            # Determine if element has meaningful child bounds smaller than itself
            has_child_box = False
            for child in elem:
                cbox = _parse_bounds(child.attrib.get("bounds"))
                if cbox and cbox != box:
                    has_child_box = True
                    break

            nodes.append({
                "bounds": clamped,
                "raw_bounds": box,
                "offscreen": offscreen,
                "width": w,
                "height": h,
                "area_ratio": area_ratio,
                "text": text,
                "content_desc": desc,
                "resource_id": res_id,
                "hint": hint,
                "class_name": cls_name,
                "clickable": clickable,
                "is_leaf": not has_child_box,
            })
        return nodes

    @staticmethod
    def _extract_failure_phrases(
        actual_result: str,
        failure_message: str,
        expected: str,
        scenario: str,
    ) -> Tuple[Optional[str], List[str]]:
        combined_actual = "\n".join(p for p in (actual_result, failure_message) if p)
        inferred_locator: Optional[str] = None
        m_loc = LOCATOR_FROM_MSG_RE.search(combined_actual)
        if m_loc:
            inferred_locator = m_loc.group(1).strip()

        phrases: List[str] = []
        seen = set()

        def _add_phrase(val: str) -> None:
            v = val.strip()
            low = v.lower()
            if len(v) < 3 or low in GENERIC_STOP_PHRASES or low in seen:
                return
            seen.add(low)
            phrases.append(v)

        for src in (actual_result, failure_message, scenario):
            if not src:
                continue
            for q in QUOTED_PHRASE_RE.findall(src):
                if inferred_locator and q.strip() == inferred_locator:
                    continue
                _add_phrase(q)
            for code in ERROR_CODE_RE.findall(src):
                _add_phrase(code)
            for cur in CURRENCY_RE.findall(src):
                _add_phrase(cur)
            low_src = src.lower()
            for marker in KNOWN_RUNTIME_ISSUE_PHRASES:
                if marker in low_src:
                    _add_phrase(marker)

        # Also check quoted values in expected if actual mentions wrong text / element found
        if expected and ("expected" in combined_actual.lower() or "text is" in combined_actual.lower()):
            for cur in CURRENCY_RE.findall(expected):
                _add_phrase(cur)

        return inferred_locator, phrases

    @classmethod
    def _score_locator_candidates(
        cls,
        nodes: List[Dict[str, Any]],
        locator: str,
    ) -> List[_CandidateMatch]:
        loc = (locator or "").strip()
        if not loc:
            return []
        loc_low = loc.lower()
        loc_short = loc.split("/")[-1].lower() if "/" in loc else loc_low

        matches: List[_CandidateMatch] = []
        for n in nodes:
            if n["area_ratio"] >= MAX_BOX_AREA_RATIO:
                continue
            res_id = n["resource_id"].lower()
            res_short = res_id.split("/")[-1] if "/" in res_id else res_id
            text = n["text"].lower()
            desc = n["content_desc"].lower()
            hint = n["hint"].lower()

            score = 0.0
            detail = ""
            if res_id and (loc_low == res_id or (len(loc_short) >= 3 and loc_short == res_short)):
                score = 0.98
                detail = f"resource-id='{n['resource_id']}'"
            elif text and loc_low == text:
                score = 0.95
                detail = f"text='{n['text']}'"
            elif desc and loc_low == desc:
                score = 0.95
                detail = f"content-desc='{n['content_desc']}'"
            elif hint and loc_low == hint:
                score = 0.92
                detail = f"hint='{n['hint']}'"
            elif len(loc_low) >= 4:
                if loc_low in res_short:
                    score = 0.87
                    detail = f"resource-id~='{n['resource_id']}'"
                elif loc_low in text or loc_low in desc:
                    score = 0.85
                    detail = f"label~='{n['text'] or n['content_desc']}'"

            if score >= MIN_CONFIDENCE:
                if n["is_leaf"]:
                    score = min(0.99, score + 0.01)
                matches.append(
                    _CandidateMatch(
                        bounds=n["bounds"],
                        confidence=score,
                        source="failed_locator",
                        detail=detail,
                        area_ratio=n["area_ratio"],
                    )
                )
        return matches

    @classmethod
    def _score_phrase_candidates(
        cls,
        nodes: List[Dict[str, Any]],
        phrases: Sequence[str],
    ) -> List[_CandidateMatch]:
        matches: List[_CandidateMatch] = []
        for n in nodes:
            if n["area_ratio"] >= MAX_BOX_AREA_RATIO:
                continue
            text_raw = n["text"]
            desc_raw = n["content_desc"]
            hint_raw = n["hint"]
            res_raw = n["resource_id"]
            fields = [
                ("text", text_raw, text_raw.lower()),
                ("content-desc", desc_raw, desc_raw.lower()),
                ("hint", hint_raw, hint_raw.lower()),
                ("resource-id", res_raw, res_raw.lower()),
            ]
            for phrase in phrases:
                p_low = phrase.lower()
                # Normalize underscores/spaces for error tokens like FEATURE_NOT_IN_PLAN
                p_norm = p_low.replace("_", " ")
                best_for_node = 0.0
                detail = ""
                for fname, raw_val, low_val in fields:
                    if not low_val:
                        continue
                    low_norm = low_val.replace("_", " ")
                    if p_low == low_val or p_norm == low_norm:
                        s = 0.93
                    elif p_low in low_val or p_norm in low_norm:
                        # Avoid weak single-word matches inside huge paragraphs unless substantial phrase
                        ratio = len(p_low) / max(1, len(low_val))
                        s = 0.88 if (len(p_low) >= 8 or ratio >= 0.35 or "_" in phrase or any(c.isdigit() for c in phrase)) else 0.72
                    else:
                        s = 0.0
                    if s > best_for_node:
                        best_for_node = s
                        detail = f"{fname} matched '{phrase}'"
                if best_for_node >= MIN_CONFIDENCE:
                    if n["is_leaf"]:
                        best_for_node = min(0.97, best_for_node + 0.02)
                    matches.append(
                        _CandidateMatch(
                            bounds=n["bounds"],
                            confidence=best_for_node,
                            source="xml_text_match",
                            detail=detail,
                            area_ratio=n["area_ratio"],
                        )
                    )
        return matches

    @classmethod
    def _score_layout_defect_candidates(
        cls,
        nodes: List[Dict[str, Any]],
        combined_issue_text: str,
    ) -> List[_CandidateMatch]:
        low = combined_issue_text.lower()
        matches: List[_CandidateMatch] = []

        if any(k in low for k in ("undersized", "touch target", "< 44")):
            undersized = [n for n in nodes if n["clickable"] and (n["width"] < 44 or n["height"] < 44) and n["area_ratio"] < MAX_BOX_AREA_RATIO]
            if len(undersized) == 1:
                n = undersized[0]
                matches.append(_CandidateMatch(n["bounds"], 0.88, "xml_layout_defect", "single undersized clickable target", n["area_ratio"]))

        elif any(k in low for k in ("unlabeled", "missing accessibility", "lack text/content-desc")):
            unlabeled = [n for n in nodes if n["clickable"] and not (n["text"] or n["content_desc"] or n["hint"]) and n["area_ratio"] < MAX_BOX_AREA_RATIO]
            if len(unlabeled) == 1:
                n = unlabeled[0]
                matches.append(_CandidateMatch(n["bounds"], 0.86, "xml_layout_defect", "single unlabeled clickable control", n["area_ratio"]))

        elif any(k in low for k in ("clipped", "off-screen", "truncated outside")):
            clipped = [n for n in nodes if n["offscreen"] and n["area_ratio"] < MAX_BOX_AREA_RATIO and n["is_leaf"]]
            if len(clipped) == 1:
                n = clipped[0]
                matches.append(_CandidateMatch(n["bounds"], 0.86, "xml_layout_defect", "clipped leaf element", n["area_ratio"]))

        return matches

    @classmethod
    def _pick_best_candidate(cls, candidates: List[_CandidateMatch]) -> Optional[_CandidateMatch]:
        if not candidates:
            return None
        # Highest confidence first; break ties by tightest (smallest) bounding box
        ordered = sorted(candidates, key=lambda c: (-round(c.confidence, 4), c.area_ratio))
        top = ordered[0]
        if top.confidence < MIN_CONFIDENCE:
            return None

        # Discard outer wrapper duplicates containing `top` cleanly
        distinct = [
            c for c in ordered[1:]
            if not _contains_box(c.bounds, top.bounds) and not _contains_box(top.bounds, c.bounds)
        ]
        if distinct:
            second = distinct[0]
            # Only reject if two separate areas tie closely on generic phrase match
            if abs(top.confidence - second.confidence) < 0.015 and top.source == "xml_text_match" and second.source == "xml_text_match":
                return None
        return top

    @classmethod
    def _find_visual_diff_candidate(
        cls,
        baseline_path: Path,
        current_path: Path,
        img_w: int,
        img_h: int,
    ) -> Optional[_CandidateMatch]:
        if Image is None or ImageChops is None or not baseline_path.exists():
            return None
        try:
            with Image.open(baseline_path).convert("RGB") as base_img, Image.open(current_path).convert("RGB") as cur_img:
                if base_img.size != cur_img.size:
                    return None
                diff = ImageChops.difference(base_img, cur_img).convert("L")
                # Ignore tiny compression noise <= 18
                mask = diff.point(lambda p: 255 if p > 18 else 0)
                bbox = mask.getbbox()
                if not bbox:
                    return None
                clamped = _clamp_box(bbox, img_w, img_h)
                if not clamped:
                    return None
                area_ratio = ((clamped[2] - clamped[0]) * (clamped[3] - clamped[1])) / max(1, img_w * img_h)
                if 0.0005 <= area_ratio <= 0.45:
                    return _CandidateMatch(
                        bounds=clamped,
                        confidence=0.85,
                        source="visual_diff",
                        detail=f"localized diff region ({area_ratio:.3f} of viewport)",
                        area_ratio=area_ratio,
                    )
        except Exception:
            return None
        return None

    @classmethod
    def identify_issue_area(
        cls,
        img_w: int,
        img_h: int,
        xml_text: str = "",
        failed_locator: str = "",
        actual_result: str = "",
        failure_message: str = "",
        expected: str = "",
        scenario: str = "",
        issue_bounds: Union[str, Sequence[int], None] = None,
        screenshot_path: Optional[Path] = None,
        baseline_screenshot_path: Optional[Path] = None,
    ) -> Optional[_CandidateMatch]:
        # 1. Explicit bounds override
        parsed_explicit = _parse_bounds(issue_bounds)
        if parsed_explicit is not None:
            clamped = _clamp_box(parsed_explicit, img_w, img_h)
            if clamped is not None:
                area_ratio = ((clamped[2] - clamped[0]) * (clamped[3] - clamped[1])) / max(1, img_w * img_h)
                if area_ratio < MAX_BOX_AREA_RATIO:
                    return _CandidateMatch(
                        bounds=clamped,
                        confidence=1.0,
                        source="explicit_bounds",
                        detail="caller-supplied exact issue bounds",
                        area_ratio=area_ratio,
                    )

        # 2. UI XML hierarchy + failure context
        nodes = cls._extract_xml_nodes(xml_text, img_w, img_h)
        if nodes:
            inferred_loc, phrases = cls._extract_failure_phrases(actual_result, failure_message, expected, scenario)
            candidates: List[_CandidateMatch] = []

            for loc in (failed_locator, inferred_loc):
                if loc:
                    candidates.extend(cls._score_locator_candidates(nodes, loc))
            best = cls._pick_best_candidate(candidates)
            if best is not None:
                return best

            if phrases:
                phrase_candidates = cls._score_phrase_candidates(nodes, phrases)
                best = cls._pick_best_candidate(phrase_candidates)
                if best is not None:
                    return best

            combined_msg = " ".join(p for p in (actual_result, failure_message, scenario) if p)
            layout_candidates = cls._score_layout_defect_candidates(nodes, combined_msg)
            best = cls._pick_best_candidate(layout_candidates)
            if best is not None:
                return best

        # 3. Localized visual diff vs baseline (only if baseline provided)
        if screenshot_path is not None and baseline_screenshot_path is not None:
            diff_cand = cls._find_visual_diff_candidate(baseline_screenshot_path, screenshot_path, img_w, img_h)
            if diff_cand is not None:
                return diff_cand

        return None

    @staticmethod
    def _should_draw_arrow(
        box: Tuple[int, int, int, int],
        img_w: int,
        img_h: int,
        include_arrow: Union[bool, str],
    ) -> bool:
        if include_arrow is False:
            return False
        if include_arrow is True:
            return True
        bw = box[2] - box[0]
        bh = box[3] - box[1]
        # Draw arrow automatically for small/medium UI elements or thin banners where eye needs guidance
        return (bw / max(1, img_w) < 0.55) or (bh / max(1, img_h) < 0.16) or min(bw, bh) < 120

    @staticmethod
    def _draw_red_arrow(
        draw: Any,
        box: Tuple[int, int, int, int],
        img_w: int,
        img_h: int,
        stroke: int,
    ) -> bool:
        x1, y1, x2, y2 = box
        cx = (x1 + x2) // 2
        cy = (y1 + y2) // 2

        min_margin = max(56, min(110, min(img_w, img_h) // 12))
        arrow_len = max(60, min(140, min(img_w, img_h) // 7))
        gap = max(6, stroke + 2)
        head_len = max(16, stroke * 3 + 4)
        head_half_w = max(10, stroke * 2 + 2)

        margins = {
            "top": y1,
            "bottom": img_h - 1 - y2,
            "left": x1,
            "right": img_w - 1 - x2,
        }
        best_side, best_space = max(margins.items(), key=lambda kv: kv[1])
        if best_space < min_margin:
            return False

        reach = min(arrow_len, best_space - 8)
        if best_side == "top":
            tip = (cx, max(0, y1 - gap))
            tail = (cx, max(4, tip[1] - reach))
        elif best_side == "bottom":
            tip = (cx, min(img_h - 1, y2 + gap))
            tail = (cx, min(img_h - 5, tip[1] + reach))
        elif best_side == "left":
            tip = (max(0, x1 - gap), cy)
            tail = (max(4, tip[0] - reach), cy)
        else:
            tip = (min(img_w - 1, x2 + gap), cy)
            tail = (min(img_w - 5, tip[0] + reach), cy)

        dx = tip[0] - tail[0]
        dy = tip[1] - tail[1]
        dist = math.hypot(dx, dy)
        if dist < head_len + 10:
            return False
        ux, uy = dx / dist, dy / dist
        px, py = -uy, ux

        shaft_end = (
            int(round(tip[0] - ux * (head_len * 0.7))),
            int(round(tip[1] - uy * (head_len * 0.7))),
        )
        base_pt = (tip[0] - ux * head_len, tip[1] - uy * head_len)
        wing1 = (int(round(base_pt[0] + px * head_half_w)), int(round(base_pt[1] + py * head_half_w)))
        wing2 = (int(round(base_pt[0] - px * head_half_w)), int(round(base_pt[1] - py * head_half_w)))

        draw.line([tail, shaft_end], fill=RED_RGB, width=stroke)
        draw.polygon([tip, wing1, wing2], fill=RED_RGB)
        return True

    @classmethod
    def _render_annotation(
        cls,
        original_path: Path,
        annotated_path: Path,
        box: Tuple[int, int, int, int],
        include_arrow: Union[bool, str] = "auto",
    ) -> Tuple[Tuple[int, int, int, int], bool]:
        with Image.open(original_path) as src:
            img = src.convert("RGB")
            img_w, img_h = img.size
            stroke = max(4, min(8, img_w // 180))
            pad = max(4, stroke)

            rect_box = (
                max(2, box[0] - pad),
                max(2, box[1] - pad),
                min(img_w - 3, box[2] + pad),
                min(img_h - 3, box[3] + pad),
            )

            draw = ImageDraw.Draw(img)
            draw.rectangle(rect_box, outline=RED_RGB, width=stroke)

            arrow_drawn = False
            if cls._should_draw_arrow(rect_box, img_w, img_h, include_arrow):
                arrow_drawn = cls._draw_red_arrow(draw, rect_box, img_w, img_h, stroke)

            annotated_path.parent.mkdir(parents=True, exist_ok=True)
            img.save(annotated_path, format="PNG")
            return rect_box, arrow_drawn

    @classmethod
    def annotate_if_issue(
        cls,
        screenshot_path: Union[str, Path],
        test_case_id: str,
        status: str = "FAIL",
        xml_path: Optional[Union[str, Path]] = None,
        xml_content: str = "",
        failed_locator: str = "",
        actual_result: str = "",
        failure_message: str = "",
        expected: str = "",
        scenario: str = "",
        issue_bounds: Union[str, Sequence[int], None] = None,
        baseline_screenshot_path: Optional[Union[str, Path]] = None,
        output_dir: Optional[Union[str, Path]] = None,
        include_arrow: Union[bool, str] = "auto",
        force_annotate: bool = False,
        base_dir: Optional[Path] = None,
    ) -> AnnotatedEvidence:
        raw_str = str(screenshot_path or "").strip()
        if not raw_str:
            return AnnotatedEvidence(test_case_id, "", "", "", False, reason="No screenshot path provided.")

        orig_path = Path(raw_str)
        if not orig_path.is_absolute() and base_dir is not None and not orig_path.exists():
            candidate = Path(base_dir) / orig_path
            if candidate.exists():
                orig_path = candidate

        def _display_path(p: Path) -> str:
            if base_dir is not None:
                try:
                    return p.resolve().relative_to(Path(base_dir).resolve()).as_posix()
                except ValueError:
                    pass
            return p.as_posix()

        orig_disp = _display_path(orig_path) if orig_path.exists() else orig_path.as_posix()
        status_norm = str(status or "").strip().upper()

        if not force_annotate and status_norm != "FAIL":
            return AnnotatedEvidence(
                test_case_id=test_case_id,
                original_path=orig_disp,
                annotated_path="",
                effective_path=orig_disp,
                annotated=False,
                reason=f"Skipped annotation for non-FAIL status '{status_norm}'.",
            )

        if Image is None or ImageDraw is None:
            return AnnotatedEvidence(
                test_case_id, orig_disp, "", orig_disp, False, reason="Pillow not installed."
            )

        if not orig_path.is_file():
            return AnnotatedEvidence(
                test_case_id, orig_disp, "", orig_disp, False, reason="Original screenshot file missing."
            )

        if orig_path.stem.lower().endswith("_annotated"):
            return AnnotatedEvidence(
                test_case_id, orig_disp, orig_disp, orig_disp, True, reason="Already annotated screenshot."
            )

        try:
            with Image.open(orig_path) as probe:
                img_w, img_h = probe.size
        except Exception as exc:
            return AnnotatedEvidence(
                test_case_id, orig_disp, "", orig_disp, False, reason=f"Unreadable image: {exc}"
            )

        if img_w < MIN_IMAGE_DIM or img_h < MIN_IMAGE_DIM:
            return AnnotatedEvidence(
                test_case_id,
                orig_disp,
                "",
                orig_disp,
                False,
                reason=f"Image {img_w}x{img_h} too small for visual annotation (placeholder/mock).",
            )

        resolved_xml = xml_content
        if not resolved_xml and xml_path:
            xp = Path(xml_path)
            if not xp.is_absolute() and base_dir is not None and not xp.exists():
                xp_rel = Path(base_dir) / xp
                if xp_rel.exists():
                    xp = xp_rel
            if xp.is_file():
                try:
                    resolved_xml = xp.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    resolved_xml = ""

        baseline_p: Optional[Path] = None
        if baseline_screenshot_path:
            bp = Path(baseline_screenshot_path)
            if not bp.is_absolute() and base_dir is not None and not bp.exists():
                bp_rel = Path(base_dir) / bp
                if bp_rel.exists():
                    bp = bp_rel
            if bp.is_file():
                baseline_p = bp

        match = cls.identify_issue_area(
            img_w=img_w,
            img_h=img_h,
            xml_text=resolved_xml,
            failed_locator=failed_locator,
            actual_result=actual_result,
            failure_message=failure_message,
            expected=expected,
            scenario=scenario,
            issue_bounds=issue_bounds,
            screenshot_path=orig_path,
            baseline_screenshot_path=baseline_p,
        )
        if match is None:
            return AnnotatedEvidence(
                test_case_id=test_case_id,
                original_path=orig_disp,
                annotated_path="",
                effective_path=orig_disp,
                annotated=False,
                reason="Issue location unclear; original screenshot kept unmarked.",
            )

        out_dir = Path(output_dir) if output_dir else orig_path.parent
        annotated_file = cls.build_annotated_path(orig_path, test_case_id, output_dir=out_dir)
        rect_box, arrow_drawn = cls._render_annotation(
            orig_path,
            annotated_file,
            match.bounds,
            include_arrow=include_arrow,
        )
        ann_disp = _display_path(annotated_file)
        return AnnotatedEvidence(
            test_case_id=test_case_id,
            original_path=orig_disp,
            annotated_path=ann_disp,
            effective_path=ann_disp,
            annotated=True,
            issue_bounds=rect_box,
            arrow_drawn=arrow_drawn,
            confidence=match.confidence,
            match_source=match.source,
            reason=f"Annotated via {match.source}: {match.detail}",
        )

    @classmethod
    def prepare_results(
        cls,
        results: List[Dict[str, Any]],
        base_dir: Optional[Path] = None,
    ) -> List[Dict[str, Any]]:
        """
        Enriches FAIL result records in-place when a non-annotated screenshot and clear
        UI issue evidence exist, updating `evidence_path` to the annotated PNG while
        preserving `original_evidence_path`. PASS / unclear results stay unmarked.
        """
        for row in results:
            status = str(row.get("status") or "").strip().upper()
            if status != "FAIL":
                continue
            ev_path = str(row.get("evidence_path") or "").strip()
            if not ev_path or not ev_path.lower().endswith(".png"):
                continue
            if ev_path.lower().endswith("_annotated.png"):
                continue

            res = cls.annotate_if_issue(
                screenshot_path=ev_path,
                test_case_id=str(row.get("test_case_id") or row.get("tc_id") or row.get("defect_id") or "TC"),
                status=status,
                xml_path=row.get("xml_path") or None,
                failed_locator=str(row.get("failed_locator") or ""),
                actual_result=str(row.get("actual_result") or ""),
                failure_message=str(row.get("remarks") or ""),
                expected=str(row.get("expected") or ""),
                scenario=str(row.get("scenario") or ""),
                issue_bounds=row.get("issue_bounds"),
                baseline_screenshot_path=row.get("baseline_screenshot_path"),
                include_arrow=row.get("include_arrow", "auto"),
                base_dir=base_dir,
            )
            if res.annotated and res.annotated_path:
                row.setdefault("original_evidence_path", res.original_path)
                row["evidence_path"] = res.annotated_path
                row["annotation_info"] = res.to_dict()
        return results
