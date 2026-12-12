# -*- coding: utf-8 -*-
"""
execution_recovery/evidence_manager.py
Chain-of-custody Evidence Artifact Manager: organizes screenshots, XML dumps, logs,
computes SHA-256 integrity hashes, verifies zero missing referenced artifacts, and prunes old runs.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class EvidenceArtifact:
    test_id: str
    artifact_type: str  # screenshot, xml, logcat, diff, json
    path: str
    sha256: str
    size_bytes: int
    captured_at: str


class EvidenceManager:
    """Manages forensic QA evidence directories, checksums, integrity audits, and retention."""

    def __init__(self, evidence_root: Path):
        self.root = Path(evidence_root)
        self.screenshots_dir = self.root / "screenshots"
        self.xml_dir = self.root / "xml"
        self.logs_dir = self.root / "logs"
        for d in (self.screenshots_dir, self.xml_dir, self.logs_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.manifest: List[EvidenceArtifact] = []

    @staticmethod
    def sha256_file(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def register_file(self, test_id: str, artifact_type: str, file_path: Path) -> EvidenceArtifact:
        if not file_path.exists():
            raise FileNotFoundError(f"Evidence file missing: {file_path}")
        art = EvidenceArtifact(
            test_id=test_id,
            artifact_type=artifact_type,
            path=file_path.as_posix(),
            sha256=self.sha256_file(file_path),
            size_bytes=file_path.stat().st_size,
            captured_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )
        self.manifest.append(art)
        return art

    def annotate_and_register(
        self,
        test_id: str,
        original_screenshot: Path,
        status: str = "FAIL",
        xml_path: Optional[Path] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Registers original screenshot unchanged and registers annotated FAIL copy when identifiable."""
        from .screenshot_annotator import ScreenshotAnnotator

        orig_art = self.register_file(test_id, "screenshot_original", original_screenshot)
        ann = ScreenshotAnnotator.annotate_if_issue(
            screenshot_path=original_screenshot,
            test_case_id=test_id,
            status=status,
            xml_path=xml_path,
            output_dir=self.screenshots_dir,
            **kwargs,
        )
        ann_art = None
        if ann.annotated and ann.annotated_path and Path(ann.annotated_path).is_file():
            ann_art = self.register_file(test_id, "screenshot_annotated", Path(ann.annotated_path))
        return {
            "original_artifact": orig_art,
            "annotated_artifact": ann_art,
            "annotation": ann,
        }

    def save_text_artifact(self, test_id: str, artifact_type: str, content: str, ext: str = "xml") -> EvidenceArtifact:
        sub = self.xml_dir if artifact_type == "xml" else self.logs_dir
        target = sub / f"{test_id}_{int(time.time() * 1000)}.{ext.lstrip('.')}"
        target.write_text(content, encoding="utf-8")
        return self.register_file(test_id, artifact_type, target)

    def save_manifest(self, filename: str = "evidence_manifest.json") -> Path:
        out = self.root / filename
        out.write_text(
            json.dumps([vars(a) for a in self.manifest], indent=2),
            encoding="utf-8",
        )
        return out

    @staticmethod
    def verify_referenced_files(results: List[Dict[str, Any]], keys: tuple[str, ...] = ("evidence_path", "xml_path")) -> Dict[str, Any]:
        """Verifies every evidence path referenced by execution results exists and is non-empty."""
        missing: List[str] = []
        empty: List[str] = []
        checked = 0
        for row in results:
            for k in keys:
                val = str(row.get(k) or "").strip()
                if not val:
                    continue
                checked += 1
                p = Path(val)
                if not p.exists():
                    missing.append(val)
                elif p.stat().st_size == 0:
                    empty.append(val)
        return {
            "checked": checked,
            "missing_count": len(missing),
            "empty_count": len(empty),
            "missing_paths": missing,
            "empty_paths": empty,
            "all_valid": len(missing) == 0 and len(empty) == 0,
        }

    @staticmethod
    def prune_old_runs(package_evidence_dir: Path, keep_last_n: int = 5) -> List[str]:
        if not package_evidence_dir.exists():
            return []
        run_dirs = sorted(
            [p for p in package_evidence_dir.iterdir() if p.is_dir() and p.name.startswith("run_")],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        removed: List[str] = []
        for old in run_dirs[max(0, keep_last_n):]:
            shutil.rmtree(old, ignore_errors=True)
            removed.append(str(old))
        return removed
