# -*- coding: utf-8 -*-
"""
core/input_collector.py
Interactive User Input Detection, Prompting, Session Caching, and Sensitive Redaction.
Detects authentication/permission/form requirements (mobile number, OTP, PIN, password, email, permissions)
from any app's UI hierarchy and collects required user details dynamically.
"""

import getpass
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any

from .models import UIControl, UserInputRequirement


SENSITIVE_KEYS = {"otp", "pin", "password", "passcode", "mobile", "phone", "secret", "token", "cvv"}


class UserInputNeededError(RuntimeError):
    """Raised in non-interactive mode when live user input (e.g. OTP/PIN/mobile) is required."""

    def __init__(self, requirement: UserInputRequirement):
        self.requirement = requirement
        super().__init__(
            f"Interactive input required for '{requirement.field_key}' "
            f"({requirement.prompt_label}) on screen '{requirement.screen_id}'."
        )


def redact_value(field_key: str, value: str) -> str:
    """Masks sensitive credentials/PII before writing logs, JSON, or Excel reports."""
    if not value:
        return ""
    # Redact inline email addresses or phone numbers in arbitrary assertion output
    masked = re.sub(r"\b[\w\.-]+@[\w\.-]+\.\w+\b", "[REDACTED_EMAIL]", value)
    masked = re.sub(r"\b(\+?\d{1,3}[-\s]?)?\d{6,10}\b", lambda m: "*" * max(0, len(m.group(0)) - 4) + m.group(0)[-4:], masked)

    low = field_key.lower()
    if any(k in low for k in SENSITIVE_KEYS):
        if len(masked) <= 2:
            return "*" * len(masked)
        if "mobile" in low or "phone" in low:
            return "*" * max(0, len(masked) - 4) + masked[-4:]
        return "*" * len(masked)
    return masked


def redact_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in data.items():
        if isinstance(v, dict):
            out[k] = redact_dict(v)
        elif isinstance(v, str):
            out[k] = redact_value(k, v)
        else:
            out[k] = v
    return out


def detect_required_inputs(xml_source: str, controls: List[UIControl], screen_id: str = "SCR-LIVE") -> List[UserInputRequirement]:
    """
    Universally detects whether the current screen requires user-specific input:
    - OS Permission dialog
    - Numeric PIN keypad (0-9 digits)
    - OTP / verification code entry
    - Mobile / Phone number entry
    - Password / Passcode entry
    - Email / Username login entry
    """
    reqs: List[UserInputRequirement] = []
    low_xml = (xml_source or "").lower()

    # 1. OS Runtime Permission Dialog
    if "permissioncontroller" in low_xml or "permission_allow_button" in low_xml or "permission_allow_foreground" in low_xml:
        reqs.append(
            UserInputRequirement(
                field_key="permission_policy",
                prompt_label="Android runtime permission dialog detected (allow/deny)",
                sensitive=False,
                control_locator="permission_allow_button",
                screen_id=screen_id,
                input_mode="permission_dialog",
            )
        )
        return reqs

    # 2. Custom numeric keypad PIN screen (digits 0..9 rendered as buttons/TextViews + PIN/passcode text)
    digit_texts = {c.text.strip() for c in controls if c.text.strip() in set("0123456789")}
    if len(digit_texts) >= 9 and any(w in low_xml for w in ("pin", "passcode", "unlock", "security code")):
        reqs.append(
            UserInputRequirement(
                field_key="pin",
                prompt_label="Enter security PIN for the app",
                sensitive=True,
                control_locator="key-keypad",
                screen_id=screen_id,
                input_mode="keypad",
            )
        )
        return reqs

    # 3. Editable input fields (EditText) or labeled verification inputs
    editable_controls = [c for c in controls if c.editable]
    for ctrl in editable_controls:
        combined = f"{ctrl.resource_id} {ctrl.content_desc} {ctrl.hint} {ctrl.text}".lower()
        loc = ctrl.best_locator()

        if any(w in combined for w in ("otp", "verification code", "verify code", "sms code")):
            reqs.append(UserInputRequirement("otp", "Enter live OTP received for verification", True, loc, screen_id, "text"))
        elif ctrl.password or any(w in combined for w in ("password", "passphrase", "pwd")):
            reqs.append(UserInputRequirement("password", "Enter account password", True, loc, screen_id, "text"))
        elif any(w in combined for w in ("pin", "passcode", "mpin")):
            reqs.append(UserInputRequirement("pin", "Enter security PIN", True, loc, screen_id, "text"))
        elif any(w in combined for w in ("mobile", "phone", "contact number", "+91")):
            reqs.append(UserInputRequirement("mobile_number", "Enter mobile/phone number", True, loc, screen_id, "text"))
        elif any(w in combined for w in ("email", "e-mail")):
            reqs.append(UserInputRequirement("email", "Enter account email address", False, loc, screen_id, "text"))
        elif any(w in combined for w in ("user", "login id", "account id")):
            reqs.append(UserInputRequirement("username", "Enter username / account ID", False, loc, screen_id, "text"))

    # 4. Catch OTP screens that use custom clickable containers (e.g. otp-boxes) instead of standard EditText
    if not reqs and any(w in low_xml for w in ("enter otp", "otp", "verification code", "resend code", "resend otp")):
        if any(w in low_xml for w in ("verify", "resend", "digits", "code")):
            otp_ctrl = next(
                (c for c in controls if c.clickable and any(k in f"{c.resource_id} {c.content_desc}".lower() for k in ("otp", "code", "digit"))),
                None,
            )
            loc = otp_ctrl.best_locator() if otp_ctrl else "otp-boxes"
            reqs.append(UserInputRequirement("otp", "Enter live OTP code shown on your device/SMS", True, loc, screen_id, "otp_boxes"))

    # 5. Session transfer / "Already signed in on another device" confirmation dialog
    if not reqs and any(w in low_xml for w in ("already signed in", "sign out that device", "signed in on another device")):
        reqs.append(
            UserInputRequirement(
                "confirm_device_switch",
                "Account is signed in on another device. Tap 'Continue here' (signs out other device) or 'Cancel'? [continue/cancel]",
                False,
                "Continue here",
                screen_id,
                "dialog_confirm",
            )
        )

    return reqs


class InteractiveInputCollector:
    """
    Manages interactive user input collection & in-memory session caching.
    Never writes raw OTPs, PINs, or passwords to source files or disk reports.
    """

    def __init__(
        self,
        preconfigured: Optional[Dict[str, str]] = None,
        interactive: bool = True,
        prompt_callback: Optional[Callable[[UserInputRequirement], str]] = None,
    ):
        self.cache: Dict[str, str] = dict(preconfigured or {})
        self.interactive = interactive
        self.prompt_callback = prompt_callback
        self.collection_history: List[Dict[str, str]] = []

    @classmethod
    def from_json_file(cls, json_path: Optional[Path], interactive: bool = True) -> "InteractiveInputCollector":
        data: Dict[str, str] = {}
        if json_path and json_path.exists():
            raw = json.loads(json_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = {str(k): str(v) for k, v in raw.items() if v is not None}
        return cls(preconfigured=data, interactive=interactive)

    def get_input(self, req: UserInputRequirement, force_prompt: bool = False) -> str:
        """
        Retrieves value from session cache or prompts the user interactively.
        OTP values default to fresh prompt if already consumed unless supplied via preconfigured.
        """
        if not force_prompt and req.field_key in self.cache and self.cache[req.field_key]:
            val = self.cache[req.field_key]
            # Consume one-time OTP from cache after retrieval so stale OTP isn't reused blindly
            if req.field_key == "otp":
                self.cache.pop("otp", None)
            return val

        if req.field_key == "permission_policy" and "permission_policy" not in self.cache and not self.interactive:
            return "allow"

        if self.prompt_callback is not None:
            val = self.prompt_callback(req)
        elif self.interactive:
            val = self._terminal_prompt(req)
        else:
            raise UserInputNeededError(req)

        val = (val or "").strip()
        if req.field_key != "otp" and val:
            self.cache[req.field_key] = val

        self.collection_history.append(
            {
                "field_key": req.field_key,
                "screen_id": req.screen_id,
                "masked_value": redact_value(req.field_key, val),
            }
        )
        return val

    @staticmethod
    def _terminal_prompt(req: UserInputRequirement) -> str:
        print(f"\n[USER INPUT REQUIRED] Screen: {req.screen_id} | Field: {req.field_key}", flush=True)
        if req.field_key == "permission_policy":
            ans = input("  -> Allow runtime permission? [allow/deny] (default: allow): ").strip().lower()
            return ans if ans in ("allow", "deny") else "allow"
        if req.sensitive and sys.stdin.isatty():
            try:
                return getpass.getpass(f"  -> {req.prompt_label} (input hidden): ")
            except Exception:
                return input(f"  -> {req.prompt_label}: ")
        print(f"  -> {req.prompt_label}: ", end="", flush=True)
        return input()

    def get_redacted_summary(self) -> Dict[str, str]:
        return {k: redact_value(k, v) for k, v in self.cache.items()}
