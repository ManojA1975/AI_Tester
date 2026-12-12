# -*- coding: utf-8 -*-
"""
reports/excel_hyperlink_manager.py
Centralized, reusable Excel evidence hyperlink manager for Kubyn 2.0 QA reports.
Automatically turns valid evidence file paths (.png, .jpg, .jpeg, .pdf, .json, .xml, .txt, .log)
into clickable Excel hyperlinks while strictly preserving sheets, columns, formatting,
bug IDs, and test results, and safely skipping missing files so zero broken links are created.
"""

from __future__ import annotations

import re
import shutil
import tempfile
from copy import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlparse

import openpyxl
from openpyxl.styles import Font


PROJECT_ROOT = Path(__file__).resolve().parent.parent

SUPPORTED_EVIDENCE_EXTENSIONS = frozenset({
    "png", "jpg", "jpeg", "pdf", "json", "xml", "txt", "log",
})

# Matches Windows/POSIX relative or absolute paths and file:// URIs ending in supported evidence extensions
EVIDENCE_PATH_RE = re.compile(
    r"""(?:file:///)?(?:[A-Za-z]:)?[^\s|;,\n\r"'<>()[\]]+\.(?:png|jpg|jpeg|pdf|json|xml|txt|log)\b""",
    re.IGNORECASE,
)


@dataclass
class HyperlinkAudit:
    workbook_path: str
    sheets_scanned: int = 0
    cells_scanned: int = 0
    evidence_cells_found: int = 0
    hyperlinks_applied: int = 0
    broken_links_removed: int = 0
    missing_files: List[str] = field(default_factory=list)
    linked_by_extension: Dict[str, int] = field(default_factory=dict)
    skipped_locked: bool = False
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "workbook_path": self.workbook_path,
            "sheets_scanned": self.sheets_scanned,
            "cells_scanned": self.cells_scanned,
            "evidence_cells_found": self.evidence_cells_found,
            "hyperlinks_applied": self.hyperlinks_applied,
            "broken_links_removed": self.broken_links_removed,
            "missing_files": list(self.missing_files),
            "linked_by_extension": dict(self.linked_by_extension),
            "skipped_locked": self.skipped_locked,
            "error": self.error,
        }


class ExcelHyperlinkManager:
    """Centralized manager converting existing and future Excel report evidence paths into safe clickable links."""

    HYPERLINK_COLOR = "0563C1"

    def __init__(
        self,
        base_dirs: Optional[Sequence[Path]] = None,
        cloud_links: Optional[Dict[str, str]] = None,
    ):
        defaults = [PROJECT_ROOT, Path.cwd()]
        self.base_dirs: List[Path] = []
        for d in list(base_dirs or []) + defaults:
            p = Path(d).resolve()
            if p not in self.base_dirs:
                self.base_dirs.append(p)
        self.cloud_links: Dict[str, str] = dict(cloud_links or {})

    @classmethod
    def extract_path_candidates(cls, text: str) -> List[str]:
        """Extracts ordered candidate evidence paths from a single cell string."""
        if not text or not isinstance(text, str):
            return []
        stripped = text.strip()
        if not stripped:
            return []

        candidates: List[str] = []
        seen = set()

        def _add(item: str) -> None:
            clean = item.strip().strip("\"'")
            if not clean:
                return
            ext = clean.rsplit(".", 1)[-1].lower() if "." in clean else ""
            if ext in SUPPORTED_EVIDENCE_EXTENSIONS and clean not in seen:
                seen.add(clean)
                candidates.append(clean)

        # 1. Whole-cell or delimiter-split segments (handles directory names with spaces cleanly)
        for seg in re.split(r"[\r\n|;]+", stripped):
            seg_clean = seg.strip()
            if "." in seg_clean and seg_clean.rsplit(".", 1)[-1].lower() in SUPPORTED_EVIDENCE_EXTENSIONS:
                # Ignore prefix labels before first path if separated differently
                if "://" in seg_clean or "/" in seg_clean or "\\" in seg_clean or " " not in seg_clean:
                    _add(seg_clean)

        # 2. Regex fallback for inline path tokens inside prose or comma-separated lists
        for m in EVIDENCE_PATH_RE.finditer(stripped):
            _add(m.group(0))

        return candidates

    @staticmethod
    def _uri_to_path(uri_or_path: str) -> Optional[Path]:
        if uri_or_path.lower().startswith("file://"):
            parsed = urlparse(uri_or_path)
            raw_p = unquote(parsed.path or "")
            if len(raw_p) >= 3 and raw_p[0] == "/" and raw_p[2] == ":":
                raw_p = raw_p[1:]
            return Path(raw_p) if raw_p else None
        return Path(uri_or_path)

    def resolve_evidence_path(
        self,
        raw_path: str,
        extra_base_dirs: Optional[Sequence[Path]] = None,
    ) -> Optional[Path]:
        """Resolves raw relative/absolute/URI path to an existing file on disk, or None if missing."""
        if not raw_path:
            return None
        cand_obj = self._uri_to_path(raw_path.strip())
        if cand_obj is None:
            return None

        try:
            if cand_obj.is_absolute():
                return cand_obj.resolve() if cand_obj.is_file() else None
        except OSError:
            return None

        search_roots: List[Path] = []
        for b in list(extra_base_dirs or []) + self.base_dirs:
            try:
                rb = Path(b).resolve()
                if rb not in search_roots:
                    search_roots.append(rb)
            except OSError:
                continue

        for root in search_roots:
            try:
                joined = (root / cand_obj).resolve()
                if joined.is_file():
                    return joined
            except OSError:
                continue
        return None

    @staticmethod
    def _apply_hyperlink_font(cell) -> None:
        """Applies standard clickable blue underline font while keeping font family, size, bold, fill, border, alignment."""
        orig = cell.font or Font(name="Calibri", size=10)
        new_font = copy(orig)
        new_font.color = ExcelHyperlinkManager.HYPERLINK_COLOR
        new_font.underline = "single"
        cell.font = new_font

    @classmethod
    def _clear_hyperlink(cls, cell) -> None:
        cell.hyperlink = None

    @staticmethod
    def _prioritize_paths(paths: Sequence[Path]) -> List[Path]:
        """Preserves original order while preferring screenshots/documents if same-cell list mixes types."""
        # Keep exact order as written by report author so cell's primary listed evidence opens first
        return list(paths)

    def link_cell(
        self,
        cell,
        extra_base_dirs: Optional[Sequence[Path]] = None,
        audit: Optional[HyperlinkAudit] = None,
    ) -> bool:
        """
        Inspects a cell's text value and attaches an Excel hyperlink if at least one valid
        evidence file exists. Never creates broken hyperlinks for missing files.
        """
        val = cell.value
        if not isinstance(val, str):
            return False

        raw_candidates = self.extract_path_candidates(val)
        if not raw_candidates:
            # Remove broken existing external hyperlink if pointing to missing local file
            if cell.hyperlink and cell.hyperlink.target:
                tgt = str(cell.hyperlink.target)
                if tgt.lower().startswith("file://") or any(tgt.lower().endswith(f".{e}") for e in SUPPORTED_EVIDENCE_EXTENSIONS):
                    if self.resolve_evidence_path(tgt, extra_base_dirs=extra_base_dirs) is None:
                        self._clear_hyperlink(cell)
                        if audit:
                            audit.broken_links_removed += 1
            return False

        if audit:
            audit.evidence_cells_found += 1

        resolved_valid: List[Path] = []
        missing_raw: List[str] = []
        sibling_dirs: List[Path] = []

        # Pass 1: Resolve full/relative paths and gather sibling parent directories
        first_pass: List[Tuple[str, Optional[Path]]] = []
        for raw in raw_candidates:
            resolved = self.resolve_evidence_path(raw, extra_base_dirs=extra_base_dirs)
            if resolved is not None and resolved.parent not in sibling_dirs:
                sibling_dirs.append(resolved.parent)
            first_pass.append((raw, resolved))

        # Pass 2: Retry any bare filenames against resolved sibling directories in the same cell
        combined_dirs = list(extra_base_dirs or []) + sibling_dirs
        for raw, resolved in first_pass:
            if resolved is None and sibling_dirs:
                resolved = self.resolve_evidence_path(raw, extra_base_dirs=combined_dirs)
            if resolved is not None:
                resolved_valid.append(resolved)
            else:
                missing_raw.append(raw)

        if audit:
            for m in missing_raw:
                if m not in audit.missing_files:
                    audit.missing_files.append(m)

        if not resolved_valid:
            if cell.hyperlink is not None:
                self._clear_hyperlink(cell)
                if audit:
                    audit.broken_links_removed += 1
            return False

        ordered = self._prioritize_paths(resolved_valid)
        primary = ordered[0]
        cloud_url = self._lookup_cloud_url(primary, raw_candidates)
        target_uri = cloud_url or primary.as_uri()
        cell.hyperlink = target_uri
        if cloud_url:
            cell.hyperlink.tooltip = f"Open {primary.name} (OneDrive Cloud Link)"
        elif len(ordered) == 1:
            cell.hyperlink.tooltip = f"Open {primary.name}"
        else:
            names = ", ".join(p.name for p in ordered[:5])
            cell.hyperlink.tooltip = f"Open {primary.name} ({len(ordered)} files: {names})"
        self._apply_hyperlink_font(cell)

        if audit:
            audit.hyperlinks_applied += 1
            ext = primary.suffix.lstrip(".").lower()
            audit.linked_by_extension[ext] = audit.linked_by_extension.get(ext, 0) + 1
        return True

    def _lookup_cloud_url(self, resolved_path: Path, raw_candidates: Sequence[str]) -> Optional[str]:
        if not self.cloud_links:
            return None
        resolved_posix = resolved_path.resolve().as_posix()
        if resolved_posix in self.cloud_links:
            return self.cloud_links[resolved_posix]
        for base in self.base_dirs:
            try:
                rel = resolved_path.resolve().relative_to(base.resolve()).as_posix()
                if rel in self.cloud_links:
                    return self.cloud_links[rel]
            except ValueError:
                continue
        for raw in raw_candidates:
            norm = raw.strip().replace("\\", "/")
            if norm in self.cloud_links:
                return self.cloud_links[norm]
        return None

    @staticmethod
    def _candidate_base_dirs(workbook_dir: Optional[Path]) -> List[Path]:
        dirs: List[Path] = []
        if workbook_dir is not None:
            for d in (workbook_dir, workbook_dir.parent, workbook_dir.parent.parent):
                if d not in dirs:
                    dirs.append(d)
        return dirs

    def apply_to_workbook(
        self,
        wb: openpyxl.Workbook,
        workbook_dir: Optional[Path] = None,
        workbook_name: str = "<in-memory>",
    ) -> HyperlinkAudit:
        """Applies safe evidence hyperlinks across every sheet and cell in an openpyxl Workbook."""
        audit = HyperlinkAudit(workbook_path=workbook_name)
        extra_dirs = self._candidate_base_dirs(workbook_dir)
        for ws in wb.worksheets:
            audit.sheets_scanned += 1
            for row in ws.iter_rows():
                for cell in row:
                    audit.cells_scanned += 1
                    self.link_cell(cell, extra_base_dirs=extra_dirs, audit=audit)
        return audit

    @classmethod
    def save_workbook(
        cls,
        wb: openpyxl.Workbook,
        output_path: Path | str,
        base_dirs: Optional[Sequence[Path]] = None,
        cloud_links: Optional[Dict[str, str]] = None,
    ) -> Tuple[Path, HyperlinkAudit]:
        """Centralized save helper: applies evidence hyperlinks cleanly before saving wb to disk."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        resolved_cloud = cloud_links
        if resolved_cloud is None:
            from .cloud_evidence_manager import load_active_cloud_links

            resolved_cloud = load_active_cloud_links(base_dirs=base_dirs)
        mgr = cls(base_dirs=base_dirs, cloud_links=resolved_cloud)
        audit = mgr.apply_to_workbook(wb, workbook_dir=out.parent, workbook_name=str(out))
        wb.save(out)
        return out, audit

    @classmethod
    def apply_to_workbook_file(
        cls,
        xlsx_path: Path | str,
        base_dirs: Optional[Sequence[Path]] = None,
        cloud_links: Optional[Dict[str, str]] = None,
    ) -> HyperlinkAudit:
        """Loads an existing .xlsx workbook, adds valid evidence hyperlinks in-place, and saves cleanly."""
        target = Path(xlsx_path)
        resolved_cloud = cloud_links
        if resolved_cloud is None:
            from .cloud_evidence_manager import load_active_cloud_links

            resolved_cloud = load_active_cloud_links(base_dirs=base_dirs)
        mgr = cls(base_dirs=base_dirs, cloud_links=resolved_cloud)
        try:
            wb = openpyxl.load_workbook(target)
        except PermissionError as exc:
            return HyperlinkAudit(workbook_path=str(target), skipped_locked=True, error=f"File locked/in use: {exc}")

        try:
            audit = mgr.apply_to_workbook(wb, workbook_dir=target.parent, workbook_name=str(target))
            # Save via sibling temp file and atomic replace when possible
            with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".xlsx", delete=False) as tmp:
                tmp_path = Path(tmp.name)
            try:
                wb.save(tmp_path)
                wb.close()
                shutil.move(str(tmp_path), str(target))
            except PermissionError as exc:
                if tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)
                audit.skipped_locked = True
                audit.error = f"File locked/in use during save: {exc}"
            except Exception:
                if tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)
                raise
        finally:
            try:
                wb.close()
            except Exception:
                pass
        return audit

    @classmethod
    def retrofit_directory(
        cls,
        excel_dir: Path | str,
        base_dirs: Optional[Sequence[Path]] = None,
    ) -> List[HyperlinkAudit]:
        """Applies hyperlinks to all non-temporary .xlsx workbooks in a directory tree."""
        root = Path(excel_dir)
        results: List[HyperlinkAudit] = []
        if not root.exists():
            return results
        for xlsx in sorted(root.rglob("*.xlsx")):
            if xlsx.name.startswith("~$"):
                continue
            results.append(cls.apply_to_workbook_file(xlsx, base_dirs=base_dirs))
        return results

    @classmethod
    def verify_workbook_hyperlinks(
        cls,
        xlsx_path: Path | str,
        base_dirs: Optional[Sequence[Path]] = None,
    ) -> Dict[str, Any]:
        """Audits a saved .xlsx file to confirm every hyperlink points to a real file on disk."""
        target = Path(xlsx_path)
        mgr = cls(base_dirs=base_dirs)
        try:
            wb = openpyxl.load_workbook(target, data_only=False)
        except PermissionError as exc:
            return {"workbook": str(target), "skipped_locked": True, "error": str(exc), "passed": False}

        total_links = 0
        cloud_links_count = 0
        broken_links: List[Dict[str, str]] = []
        by_ext: Dict[str, int] = {}
        unlinked_missing: List[str] = []
        unlinked_valid: List[str] = []

        extra_dirs = cls._candidate_base_dirs(target.parent)
        try:
            for ws in wb.worksheets:
                for row in ws.iter_rows():
                    for cell in row:
                        val_str = cell.value if isinstance(cell.value, str) else ""
                        cands = cls.extract_path_candidates(val_str) if val_str else []
                        if cell.hyperlink and cell.hyperlink.target:
                            total_links += 1
                            tgt = str(cell.hyperlink.target)
                            if tgt.lower().startswith(("http://", "https://")):
                                cloud_links_count += 1
                                if cands:
                                    ext = Path(cands[0]).suffix.lstrip(".").lower()
                                    if ext:
                                        by_ext[ext] = by_ext.get(ext, 0) + 1
                                continue
                            resolved = mgr.resolve_evidence_path(tgt, extra_base_dirs=extra_dirs)
                            if resolved is None:
                                broken_links.append({"sheet": ws.title, "cell": cell.coordinate, "target": tgt})
                            else:
                                ext = resolved.suffix.lstrip(".").lower()
                                by_ext[ext] = by_ext.get(ext, 0) + 1
                        elif cands:
                            any_valid = any(mgr.resolve_evidence_path(c, extra_base_dirs=extra_dirs) is not None for c in cands)
                            if any_valid:
                                unlinked_valid.append(f"{ws.title}!{cell.coordinate}")
                            else:
                                unlinked_missing.extend(cands)
        finally:
            wb.close()

        return {
            "workbook": str(target),
            "skipped_locked": False,
            "total_hyperlinks": total_links,
            "cloud_hyperlinks": cloud_links_count,
            "broken_links": broken_links,
            "linked_by_extension": by_ext,
            "unlinked_missing_files_count": len(unlinked_missing),
            "unlinked_valid_cells": unlinked_valid,
            "passed": len(broken_links) == 0 and len(unlinked_valid) == 0,
        }
