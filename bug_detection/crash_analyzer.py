# -*- coding: utf-8 -*-
"""
bug_detection/crash_analyzer.py
Parses Android FATAL EXCEPTION stacks, ANR traces, native SIGSEGV/SIGABRT tombstones,
React Native/Flutter JS/Dart errors, and UI crash dialogs into canonical crash signatures.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class CrashReport:
    crashed: bool
    crash_type: str  # JAVA_FATAL, ANR, NATIVE_SIGNAL, JS_DART_ERROR, UI_CRASH_DIALOG, NONE
    severity: str    # BLOCKER, CRITICAL, NONE
    exception_class: str = ""
    message: str = ""
    root_frame: str = ""
    signature: str = ""
    process: str = ""
    raw_excerpt: List[str] = field(default_factory=list)


class CrashAnalyzer:
    """Extracts and normalizes mobile application crash signatures from logcat or XML hierarchy."""

    FATAL_RE = re.compile(r"FATAL EXCEPTION:\s*(\S+)")
    EXCEPTION_RE = re.compile(r"^\s*(?:Caused by:\s*)?([a-zA-Z0-9_.$]+(?:Exception|Error|Throwable)):\s*(.*)$")
    ANR_RE = re.compile(r"ANR in\s+([a-zA-Z0-9_.$]+)")
    NATIVE_SIG_RE = re.compile(r"Fatal signal\s+\d+\s+\((SIG[A-Z0-9]+)\)")
    RN_FLUTTER_RE = re.compile(r"(ReactNativeJS|flutter)\s*:.*?(Error|Exception):\s*(.+)", re.I)
    FRAME_RE = re.compile(r"^\s*at\s+([a-zA-Z0-9_.$<>]+)\(")
    HEX_TID_RE = re.compile(r"(0x[0-9a-fA-F]+|\b\d{4,}\b)")

    UI_CRASH_MARKERS = (
        "has stopped",
        "keeps stopping",
        "isn't responding",
        "app isn't responding",
        "close app",
    )

    @classmethod
    def analyze_xml_hierarchy(cls, xml_source: str) -> Optional[CrashReport]:
        low = (xml_source or "").lower()
        hit = next((m for m in cls.UI_CRASH_MARKERS if m in low), None)
        if not hit:
            return None
        ctype = "ANR" if "responding" in hit else "UI_CRASH_DIALOG"
        sig = hashlib.sha1(f"{ctype}:{hit}".encode("utf-8")).hexdigest()[:12]
        return CrashReport(
            crashed=True,
            crash_type=ctype,
            severity="BLOCKER",
            exception_class=ctype,
            message=f"System crash/ANR dialog visible: '{hit}'",
            signature=sig,
        )

    @classmethod
    def analyze_logcat(cls, log_text: str, target_package: str = "") -> CrashReport:
        """Parses Android logcat text for fatal Java/Kotlin/Native/RN/Flutter crashes and ANRs."""
        lines = (log_text or "").splitlines()
        if not lines:
            return CrashReport(False, "NONE", "NONE")

        for idx, line in enumerate(lines):
            # 1. Native tombstone
            nm = cls.NATIVE_SIG_RE.search(line)
            if nm:
                sig_name = nm.group(1)
                excerpt = lines[idx : min(len(lines), idx + 12)]
                sig = cls._normalize_signature("NATIVE_SIGNAL", sig_name, line)
                return CrashReport(
                    crashed=True,
                    crash_type="NATIVE_SIGNAL",
                    severity="BLOCKER",
                    exception_class=sig_name,
                    message=line.strip(),
                    signature=sig,
                    raw_excerpt=excerpt,
                )

            # 2. ANR event
            am = cls.ANR_RE.search(line)
            if am and (not target_package or target_package in line):
                proc = am.group(1)
                excerpt = lines[idx : min(len(lines), idx + 10)]
                sig = cls._normalize_signature("ANR", proc, line)
                return CrashReport(
                    crashed=True,
                    crash_type="ANR",
                    severity="BLOCKER",
                    exception_class="ApplicationNotResponding",
                    message=line.strip(),
                    process=proc,
                    signature=sig,
                    raw_excerpt=excerpt,
                )

            # 3. Java/Kotlin FATAL EXCEPTION
            fm = cls.FATAL_RE.search(line)
            if fm:
                proc = fm.group(1)
                excerpt = lines[idx : min(len(lines), idx + 25)]
                block_text = "\n".join(excerpt)
                if target_package and target_package not in block_text and f"Process: {target_package}" not in block_text:
                    continue
                exc_cls, exc_msg, root_frame = cls._extract_stack_details(excerpt, target_package)
                sig = cls._normalize_signature("JAVA_FATAL", f"{exc_cls}:{root_frame}", exc_msg)
                return CrashReport(
                    crashed=True,
                    crash_type="JAVA_FATAL",
                    severity="BLOCKER",
                    exception_class=exc_cls,
                    message=exc_msg,
                    root_frame=root_frame,
                    process=proc,
                    signature=sig,
                    raw_excerpt=excerpt,
                )

            # 4. React Native / Flutter fatal runtime errors
            rm = cls.RN_FLUTTER_RE.search(line)
            if rm:
                runtime, err_kind, err_msg = rm.group(1), rm.group(2), rm.group(3)
                sig = cls._normalize_signature("JS_DART_ERROR", f"{runtime}:{err_kind}", err_msg)
                return CrashReport(
                    crashed=True,
                    crash_type="JS_DART_ERROR",
                    severity="CRITICAL",
                    exception_class=f"{runtime}.{err_kind}",
                    message=err_msg.strip(),
                    signature=sig,
                    raw_excerpt=lines[idx : min(len(lines), idx + 8)],
                )

        return CrashReport(False, "NONE", "NONE")

    @classmethod
    def _extract_stack_details(cls, excerpt: List[str], target_package: str) -> tuple[str, str, str]:
        exc_cls, exc_msg, first_frame, pkg_frame = "Exception", "", "", ""
        for ln in excerpt:
            clean = ln.split("): ", 1)[-1] if "): " in ln else ln
            em = cls.EXCEPTION_RE.match(clean)
            if em:
                exc_cls = em.group(1)
                exc_msg = em.group(2).strip()
            frm = cls.FRAME_RE.match(clean)
            if frm:
                frame_name = frm.group(1)
                if not first_frame:
                    first_frame = frame_name
                if target_package and target_package in frame_name and not pkg_frame:
                    pkg_frame = frame_name
        return exc_cls, exc_msg, (pkg_frame or first_frame)

    @classmethod
    def _normalize_signature(cls, kind: str, key: str, raw_msg: str) -> str:
        norm_msg = cls.HEX_TID_RE.sub("<N>", raw_msg.strip())[:140]
        return hashlib.sha1(f"{kind}|{key}|{norm_msg}".encode("utf-8", errors="replace")).hexdigest()[:14]

    @classmethod
    def capture_from_device(cls, device_manager, package_name: str = "", tail_lines: int = 400) -> CrashReport:
        """Pulls recent Android logcat buffer from live device and scans for crashes."""
        code, out, _ = device_manager.run_adb(["logcat", "-d", "-v", "time", "-t", str(tail_lines)], timeout_sec=15)
        if code != 0:
            return CrashReport(False, "NONE", "NONE")
        return cls.analyze_logcat(out, target_package=package_name)
