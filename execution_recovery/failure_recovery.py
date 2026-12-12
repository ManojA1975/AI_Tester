# -*- coding: utf-8 -*-
"""
execution_recovery/failure_recovery.py
Tiered Self-Healing Failure Recovery Engine for Android UI execution:
handles notification shade/keyboard overlays, system permission dialogs,
off-app drift, soft relaunch, and driver session restarts.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class RecoveryStepResult:
    tier: str
    attempted: bool
    recovered: bool
    details: str


class FailureRecovery:
    """Executes progressively stronger UI/session healing actions when a step stalls."""

    DIALOG_DISMISS_LABELS = ("Allow", "While using the app", "OK", "Close", "Dismiss", "Not now", "Got it")

    def __init__(self, device_manager=None, driver=None, package_name: str = "", launch_activity: str = ""):
        self.dev_mgr = device_manager
        self.driver = driver
        self.package_name = package_name
        self.launch_activity = launch_activity
        self.recovery_log: List[RecoveryStepResult] = []

    def dismiss_blocking_overlays(self) -> RecoveryStepResult:
        """Tier 1: Clears keyboard, notification shade, or harmless permission/promo popups."""
        actions = []
        if self.driver is not None:
            try:
                src = self.driver.page_source or ""
                if "com.android.systemui" in src:
                    self.driver.back()
                    actions.append("backed out of Android SystemUI shade")
                for label in self.DIALOG_DISMISS_LABELS:
                    if f'text="{label}"' in src or f'content-desc="{label}"' in src:
                        elems = self.driver.find_elements("xpath", f"//*[@text='{label}' or @content-desc='{label}']")
                        if elems:
                            elems[0].click()
                            actions.append(f"tapped overlay '{label}'")
                            break
            except Exception as exc:
                return RecoveryStepResult("tier1_overlay", True, False, f"Overlay dismiss failed: {exc}")

        if self.dev_mgr is not None and not actions:
            try:
                self.dev_mgr.dismiss_keyboard()
                actions.append("dismissed soft keyboard")
            except Exception:
                pass

        return RecoveryStepResult(
            "tier1_overlay",
            True,
            bool(actions),
            "; ".join(actions) if actions else "No blocking overlay detected.",
        )

    def recover_app_foreground(self) -> RecoveryStepResult:
        """Tier 2: Brings target app back into foreground without wiping session state."""
        if not self.package_name:
            return RecoveryStepResult("tier2_foreground", False, False, "No target package configured.")
        if self.driver is not None:
            try:
                if hasattr(self.driver, "activate_app"):
                    self.driver.activate_app(self.package_name)
                    return RecoveryStepResult("tier2_foreground", True, True, f"Activated {self.package_name} via Appium.")
            except Exception:
                pass
        if self.dev_mgr is not None:
            ok = self.dev_mgr.launch_app(self.package_name, activity=self.launch_activity or None)
            return RecoveryStepResult("tier2_foreground", True, ok, f"Launched {self.package_name} via ADB.")
        return RecoveryStepResult("tier2_foreground", False, False, "No driver or DeviceManager available.")

    def cold_relaunch_app(self) -> RecoveryStepResult:
        """Tier 3: Force-stops and cleanly relaunches the target application."""
        if not self.package_name or self.dev_mgr is None:
            return RecoveryStepResult("tier3_relaunch", False, False, "DeviceManager/package required for cold relaunch.")
        self.dev_mgr.force_stop_app(self.package_name)
        time.sleep(0.5)
        ok = self.dev_mgr.launch_app(self.package_name, activity=self.launch_activity or None)
        return RecoveryStepResult("tier3_relaunch", True, ok, f"Cold-relaunched {self.package_name}: ok={ok}.")

    def recover(self, allow_cold_relaunch: bool = False, verify_fn: Optional[Callable[[], bool]] = None) -> bool:
        """Runs recovery tiers in escalating order until verify_fn succeeds (or Tier 2 finishes)."""
        tiers = [self.dismiss_blocking_overlays, self.recover_app_foreground]
        if allow_cold_relaunch:
            tiers.append(self.cold_relaunch_app)

        for fn in tiers:
            res = fn()
            self.recovery_log.append(res)
            if verify_fn is not None:
                try:
                    if verify_fn():
                        return True
                except Exception:
                    pass
            elif res.recovered:
                return True
        return False
