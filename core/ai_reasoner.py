# -*- coding: utf-8 -*-
"""
core/ai_reasoner.py
Hybrid AI Intelligence Engine for Universal Mobile App Understanding.
Combines optional LLM reasoning (Gemini / OpenAI via REST if API keys are available)
with a deterministic Local Semantic Engine so the framework always runs cleanly offline or online.
"""

import json
import os
import re
from typing import Dict, List, Any, Optional, Tuple

try:
    import requests
except ImportError:
    requests = None

from .models import UIControl, ScreenNode, AppModel


class AIReasoner:
    def __init__(self, provider: str = "auto", gemini_model: str = "gemini-2.5-flash", openai_model: str = "gpt-4o-mini"):
        self.provider = provider
        self.gemini_model = gemini_model
        self.openai_model = openai_model
        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    def active_backend(self) -> str:
        if self.provider == "local" or requests is None:
            return "local_semantic"
        if self.provider in ("auto", "gemini") and self.gemini_key:
            return "gemini"
        if self.provider in ("auto", "openai") and self.openai_key:
            return "openai"
        return "local_semantic"

    def _call_llm_json(self, prompt: str, timeout_sec: int = 12) -> Optional[Dict[str, Any]]:
        backend = self.active_backend()
        if backend == "local_semantic" or requests is None:
            return None
        try:
            if backend == "gemini":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.gemini_model}:generateContent?key={self.gemini_key}"
                payload = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
                }
                resp = requests.post(url, json=payload, timeout=timeout_sec)
                if resp.status_code == 200:
                    txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(txt)
            elif backend == "openai":
                url = "https://api.openai.com/v1/chat/completions"
                headers = {"Authorization": f"Bearer {self.openai_key}", "Content-Type": "application/json"}
                payload = {
                    "model": self.openai_model,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                }
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout_sec)
                if resp.status_code == 200:
                    txt = resp.json()["choices"][0]["message"]["content"]
                    return json.loads(txt)
        except Exception:
            pass
        return None

    def classify_screen(
        self,
        screen_id: str,
        package_name: str,
        controls: List[UIControl],
        texts: List[str],
        use_llm: bool = True,
    ) -> Dict[str, Any]:
        """
        Infers screen_name, module, screen_role, is_sensitive, and summary from live UI metadata.
        """
        if use_llm and self.active_backend() != "local_semantic":
            compact_controls = [
                {"role": c.semantic_role, "label": c.label(), "id": c.resource_id.split("/")[-1]}
                for c in controls[:25]
                if c.label() or c.resource_id
            ]
            prompt = (
                f"Analyze this Android screen for app '{package_name}'.\n"
                f"Visible texts: {texts[:20]}\n"
                f"Interactive controls: {compact_controls}\n"
                "Return JSON with keys: screen_name, module, screen_role "
                "(one of: auth, otp, pin, onboarding, permission, dashboard, form, list, settings, detail, search, dialog, content), "
                "is_sensitive (bool), summary (1 concise sentence)."
            )
            ai_res = self._call_llm_json(prompt)
            if isinstance(ai_res, dict) and "screen_name" in ai_res:
                return {
                    "screen_name": str(ai_res.get("screen_name", screen_id))[:60],
                    "module": str(ai_res.get("module", "Core Module"))[:50],
                    "screen_role": str(ai_res.get("screen_role", "content")),
                    "is_sensitive": bool(ai_res.get("is_sensitive", False)),
                    "summary": str(ai_res.get("summary", ""))[:200],
                    "classified_by": self.active_backend(),
                }

        return self._classify_screen_local(screen_id, controls, texts)

    @staticmethod
    def _classify_screen_local(screen_id: str, controls: List[UIControl], texts: List[str]) -> Dict[str, Any]:
        blob = " ".join(texts[:35]).lower()
        ctrl_blob = " ".join(c.label().lower() for c in controls[:30])
        full = f"{blob} {ctrl_blob}"

        editable_cnt = sum(1 for c in controls if c.editable)
        has_password = any(c.password for c in controls)

        if "permissioncontroller" in full or ("allow" in full and "deny" in full and "while using" in full):
            role, module, name, sensitive = "permission", "System Permissions", "Runtime Permission Dialog", False
        elif any(w in full for w in ("otp", "verification code", "resend code", "resend otp")):
            role, module, name, sensitive = "otp", "Authentication & Access", "OTP Verification", True
        elif sum(1 for c in controls if c.text.strip() in set("0123456789")) >= 9 and any(w in full for w in ("pin", "passcode", "unlock", "security code")):
            role, module, name, sensitive = "pin", "Authentication & Access", "PIN Lock / Keypad", True
        elif has_password or any(w in full for w in ("enter your mobile", "sign in", "log in", "forgot password", "create account")):
            role, module, name, sensitive = "auth", "Authentication & Access", "Login / Authentication", True
        elif any(w in full for w in ("mark read all", "new notifications", "unread notifications")):
            role, module, name, sensitive = "notifications", "Notifications & Alerts", "Notifications Center", False
        elif any(w in full for w in ("current balance", "quick actions", "money profiles", "recent activity")):
            role, module, name, sensitive = "dashboard", "Dashboard & Overview", "Home Dashboard", False
        elif editable_cnt >= 1 and any(w in full for w in ("new entry", "add income", "add expense", "create goal", "payment method", "save", "submit")):
            role, module, name, sensitive = "form", "Forms & Input Workflows", "Data Entry Form", False
        elif any(w in full for w in ("spending statistic", "category breakdown", "top categories", "total amount · this month")):
            role, module, name, sensitive = "analytics", "Analytics & Insights", "Spend Analytics", False
        elif any(w in full for w in ("cash wallet", "income source", "expense source", "all income", "all expense", "total current balance")):
            role, module, name, sensitive = "history", "Transaction History & Wallets", "Transaction History", False
        elif any(w in full for w in ("point camera", "scan qr", "flashlight", "upi id", "upload qr", "gallery")):
            role, module, name, sensitive = "scanner", "Payments & QR Scanner", "QR Scan & Pay", False
        elif any(w in full for w in ("ask kuboo", "hey kubyn", "ai assistant", "type a message", "voice entry")):
            role, module, name, sensitive = "ai_assistant", "AI & Voice Assistant", "AI Assistant", False
        elif any(w in full for w in ("user guide", "help & support", "privacy policy", "terms & conditions", "about vibexio", "app version", "feedback")):
            role, module, name, sensitive = "help_legal", "Help, Support & Legal", "Help & Legal", False
        elif any(w in full for w in ("change security pin", "manage devices", "security alerts", "biometric")):
            role, module, name, sensitive = "security", "Security & Devices", "Security Settings", True
        elif any(w in full for w in ("profile photo", "app theme", "choose language", "notification settings", "finance hub", "more features")):
            role, module, name, sensitive = "settings", "Settings & Account", "Account & Settings", False
        elif any(w in full for w in ("get started", "let's start", "lets start", "skip", "welcome")) and editable_cnt == 0:
            role, module, name, sensitive = "onboarding", "Onboarding", "Welcome / Onboarding", False
        elif any(w in full for w in ("search", "filter", "sort by")):
            role, module, name, sensitive = "search", "Search & Discovery", "Search / Filter View", False
        elif editable_cnt >= 2:
            role, module, name, sensitive = "form", "Forms & Input Workflows", "Data Entry Form", False
        elif any(c.scrollable for c in controls):
            role, module, name, sensitive = "list", "Content & Feeds", "Scrollable List / Feed", False
        else:
            role, module, name, sensitive = "content", "General Features", "Feature Screen", False

        # Derive clean human-readable screen_name from prominent non-navigation header texts
        ignored_titles = {"action_bar_root", "content", "decor_content_parent", "back", "close", "menu", "ok", "cancel", "select", "account"}
        header_candidates = [
            t.strip()
            for t in texts[:12]
            if 2 <= len(t.strip()) <= 35
            and not t.strip().isdigit()
            and not (len(t.strip()) == 1 and ord(t.strip()) >= 0xE000)
            and t.strip().lower() not in ignored_titles
        ]
        if header_candidates and role not in ("pin", "otp", "permission"):
            title = header_candidates[0]
            if title.lower() not in name.lower():
                name = f"{title} ({name.split('/')[0].strip()})"

        return {
            "screen_name": name[:60],
            "module": module,
            "screen_role": role,
            "is_sensitive": sensitive,
            "summary": f"Detected {len(controls)} controls ({sum(1 for c in controls if c.clickable)} clickable, {editable_cnt} editable) in role '{role}'.",
            "classified_by": "local_semantic",
        }

    @staticmethod
    def suggest_test_inputs(control: UIControl) -> Dict[str, str]:
        """Generates universal positive, negative, and boundary test data based on input semantics."""
        combined = f"{control.resource_id} {control.content_desc} {control.hint} {control.text}".lower()

        if any(w in combined for w in ("email", "e-mail")):
            return {
                "valid": "qa.tester@example.com",
                "invalid_format": "not-an-email@",
                "empty": "",
                "boundary_long": ("a" * 64) + "@example.com",
            }
        if any(w in combined for w in ("mobile", "phone", "tel", "contact")):
            return {
                "valid": "9876543210",
                "invalid_format": "12345abc",
                "empty": "",
                "boundary_short": "123",
            }
        if control.password or "password" in combined:
            return {
                "valid": "QaTest@1234",
                "invalid_format": "12",
                "empty": "",
                "boundary_long": "P" * 128,
            }
        if any(w in combined for w in ("amount", "price", "qty", "quantity", "number", "age")):
            return {
                "valid": "150",
                "invalid_format": "-50",
                "zero": "0",
                "empty": "",
                "alpha": "abc",
            }
        if "search" in combined:
            return {
                "valid": "test",
                "empty": "   ",
                "special_chars": "@#$%^&*()",
                "boundary_long": "query_" * 15,
            }
        return {
            "valid": "QA_AUTOMATION_TEST",
            "empty": "",
            "whitespace": "   ",
            "special_chars": "<script>alert(1)</script>",
            "boundary_long": "T" * 120,
        }

    @staticmethod
    def synthesize_user_journeys(app_model: AppModel) -> List[Dict[str, Any]]:
        """Identifies multi-screen end-to-end journeys directly from the discovered AppModel graph."""
        journeys: List[Dict[str, Any]] = []
        screens = app_model.screens

        auth_screens = [s.screen_id for s in screens.values() if s.screen_role in ("auth", "otp", "pin")]
        if auth_screens:
            journeys.append({
                "journey_id": "JRN-AUTH-01",
                "name": "Authentication & Session Lifecycle Journey",
                "screen_ids": auth_screens,
                "journey_type": "Integration",
                "description": "Validates authentication entry, session protection, and background/foreground resilience.",
            })

        form_screens = [s.screen_id for s in screens.values() if s.screen_role == "form" or any(c.editable for c in s.controls)]
        if form_screens:
            journeys.append({
                "journey_id": "JRN-FORM-01",
                "name": "Interactive Form & Input Validation Journey",
                "screen_ids": form_screens,
                "journey_type": "Negative",
                "description": "Validates form inputs against empty, whitespace, boundary, and valid inputs.",
            })

        # Multi-screen traversal across connected screens
        nav_screens = [s.screen_id for s in screens.values() if s.screen_role not in ("permission",)]
        if len(nav_screens) >= 2:
            journeys.append({
                "journey_id": "JRN-NAV-01",
                "name": "End-to-End Multi-Screen Navigation & Back-Stack Journey",
                "screen_ids": nav_screens[:8],
                "journey_type": "Integration",
                "description": "Traverses discovered screen graph edges and validates navigation back-stack stability.",
            })

        return journeys
