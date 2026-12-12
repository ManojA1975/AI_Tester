# -*- coding: utf-8 -*-
"""
reports/cloud_evidence_manager.py
Specific-People ("Users with view permission", sign-in required) OneDrive cloud
evidence uploader and sharing manager for Kubyn 2.0 Excel QA & Bug Reports.

Security Policy:
- NEVER enables or creates "Anyone with the link" (anonymous) sharing links.
- Requires Microsoft Graph OAuth Device Code (or explicit bearer token) authentication
  BEFORE uploading files or updating Excel hyperlinks.
- Grants read-only ("read") View permission exclusively to explicitly provided
  recipient email addresses with `requireSignIn=True`.
- Preserves all original local evidence files and existing Excel formatting/sheets.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import quote

import requests

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from reports.excel_hyperlink_manager import ExcelHyperlinkManager, PROJECT_ROOT
else:
    from .excel_hyperlink_manager import ExcelHyperlinkManager, PROJECT_ROOT

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
DEFAULT_REGISTRY_PATH = PROJECT_ROOT / "reports" / "onedrive_evidence_links.json"
DEFAULT_TOKEN_PATH = Path.home() / ".kubyn" / "onedrive_token.json"
SIMPLE_UPLOAD_LIMIT = 4 * 1024 * 1024
CHUNK_SIZE = 320 * 1024 * 10  # 3.2 MiB (multiple of 320 KiB per Graph API requirement)
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


class OneDriveAuthError(RuntimeError):
    """Raised when no valid OneDrive / Microsoft Graph authorization is available."""


class OneDrivePolicyError(RuntimeError):
    """Raised when an operation violates sharing policy (e.g. anonymous links or policy denial)."""


@dataclass
class CloudLinkRecord:
    rel_path: str
    sha256: str
    share_url: str
    recipients: List[str] = field(default_factory=list)
    item_id: str = ""
    web_url: str = ""
    scope: str = "users"
    link_type: str = "view"
    require_sign_in: bool = True
    remote_path: str = ""
    uploaded_at: str = ""
    verified_authorized: bool = False
    verified_unauthorized_blocked: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _encode_drive_path(remote_path: str) -> str:
    clean = "/".join(seg for seg in remote_path.replace("\\", "/").split("/") if seg)
    return "/".join(quote(seg, safe="") for seg in clean.split("/"))


def normalize_recipients(recipients: UnionStrSeq) -> List[str]:
    if isinstance(recipients, str):
        raw_items = [p.strip() for p in re.split(r"[;,\s]+", recipients) if p.strip()]
    else:
        raw_items = [str(p).strip() for p in (recipients or []) if str(p).strip()]

    cleaned: List[str] = []
    seen = set()
    for email in raw_items:
        low = email.lower()
        if not EMAIL_RE.match(low):
            raise ValueError(f"Invalid recipient email address: '{email}'")
        if low not in seen:
            seen.add(low)
            cleaned.append(low)
    if not cleaned:
        raise ValueError(
            "Explicit recipient email addresses are required for Specific People View sharing. "
            "Set KUBYN_ONEDRIVE_RECIPIENTS or pass --recipients."
        )
    return sorted(cleaned)


UnionStrSeq = Optional[Any]


class OneDriveGraphClient:
    """Microsoft Graph OneDrive client enforcing Device Code OAuth and Specific-People read-only sharing."""

    def __init__(
        self,
        access_token: Optional[str] = None,
        token_path: Optional[Path] = None,
        session: Optional[requests.Session] = None,
        timeout_sec: float = 30.0,
    ):
        self.token_path = Path(token_path) if token_path else DEFAULT_TOKEN_PATH
        self.session = session or requests.Session()
        self.timeout_sec = timeout_sec
        self._access_token = (access_token or "").strip() or self._load_saved_token()

    def _load_saved_token(self) -> str:
        env_tok = os.environ.get("KUBYN_ONEDRIVE_TOKEN", "").strip()
        if env_tok:
            return env_tok
        if self.token_path.is_file():
            try:
                data = json.loads(self.token_path.read_text(encoding="utf-8"))
                tok = str(data.get("access_token") or "").strip()
                expires_at = float(data.get("expires_at") or 0)
                if tok and (expires_at == 0 or expires_at > time.time() + 60):
                    return tok
                refresh_tok = str(data.get("refresh_token") or "").strip()
                client_id = str(data.get("client_id") or os.environ.get("KUBYN_ONEDRIVE_CLIENT_ID") or "").strip()
                tenant = str(data.get("tenant_id") or os.environ.get("KUBYN_ONEDRIVE_TENANT_ID") or "common").strip()
                if refresh_tok and client_id:
                    return self.refresh_access_token(client_id=client_id, refresh_token=refresh_tok, tenant_id=tenant)
            except Exception:
                return ""
        return ""

    @property
    def has_token(self) -> bool:
        return bool(self._access_token)

    def _headers(self, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        if not self._access_token:
            raise OneDriveAuthError(
                "OneDrive access token missing. Authenticate first via Microsoft Graph OAuth Device Code: "
                "`python reports/cloud_evidence_manager.py --device-login --client-id <CLIENT_ID>` "
                "or set KUBYN_ONEDRIVE_TOKEN."
            )
        hdrs = {"Authorization": f"Bearer {self._access_token}"}
        if extra:
            hdrs.update(extra)
        return hdrs

    def save_token_payload(self, payload: Dict[str, Any], client_id: str = "", tenant_id: str = "common") -> None:
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        expires_in = int(payload.get("expires_in", 3600))
        record = {
            "access_token": payload.get("access_token", ""),
            "refresh_token": payload.get("refresh_token", ""),
            "expires_at": time.time() + expires_in,
            "client_id": client_id,
            "tenant_id": tenant_id,
            "scope": payload.get("scope", ""),
        }
        self.token_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        self._access_token = str(record["access_token"])

    def request_device_code(
        self,
        client_id: str,
        tenant_id: str = "common",
        scope: str = "Files.ReadWrite offline_access User.Read",
    ) -> Dict[str, Any]:
        url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/devicecode"
        resp = self.session.post(url, data={"client_id": client_id, "scope": scope}, timeout=self.timeout_sec)
        resp.raise_for_status()
        return resp.json()

    def poll_device_token(
        self,
        client_id: str,
        device_code: str,
        tenant_id: str = "common",
        interval_sec: int = 5,
        timeout_sec: int = 300,
    ) -> str:
        url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            resp = self.session.post(
                url,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    "client_id": client_id,
                    "device_code": device_code,
                },
                timeout=self.timeout_sec,
            )
            data = resp.json()
            if resp.status_code == 200 and data.get("access_token"):
                self.save_token_payload(data, client_id=client_id, tenant_id=tenant_id)
                return self._access_token
            err = data.get("error", "")
            if err == "authorization_pending":
                time.sleep(max(1, interval_sec))
                continue
            if err == "slow_down":
                interval_sec += 5
                time.sleep(interval_sec)
                continue
            raise OneDriveAuthError(f"OneDrive device authentication failed ({err}): {data.get('error_description', data)}")
        raise OneDriveAuthError("Timed out waiting for OneDrive device code login.")

    def authenticate_device_code(
        self,
        client_id: str,
        tenant_id: str = "common",
        prompt_callback: Optional[Callable[[str, str, str], None]] = None,
        timeout_sec: int = 300,
    ) -> str:
        """Runs interactive Microsoft Graph OAuth 2.0 Device Code flow and persists tokens."""
        dc = self.request_device_code(client_id=client_id, tenant_id=tenant_id)
        verification_uri = str(dc.get("verification_uri") or "https://microsoft.com/devicelogin")
        user_code = str(dc.get("user_code") or "")
        message = str(dc.get("message") or f"To sign in, open {verification_uri} and enter code {user_code}.")
        if prompt_callback is not None:
            prompt_callback(verification_uri, user_code, message)
        else:
            print(message, flush=True)
        return self.poll_device_token(
            client_id=client_id,
            device_code=str(dc["device_code"]),
            tenant_id=tenant_id,
            interval_sec=int(dc.get("interval", 5)),
            timeout_sec=timeout_sec,
        )

    def refresh_access_token(self, client_id: str, refresh_token: str, tenant_id: str = "common") -> str:
        url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        resp = self.session.post(
            url,
            data={
                "grant_type": "refresh_token",
                "client_id": client_id,
                "refresh_token": refresh_token,
                "scope": "Files.ReadWrite offline_access User.Read",
            },
            timeout=self.timeout_sec,
        )
        if resp.status_code != 200:
            raise OneDriveAuthError(f"Failed to refresh OneDrive token: {resp.text}")
        data = resp.json()
        self.save_token_payload(data, client_id=client_id, tenant_id=tenant_id)
        return self._access_token

    def upload_file(self, local_path: Path, remote_path: str) -> Dict[str, Any]:
        if not local_path.is_file():
            raise FileNotFoundError(f"Cannot upload missing file: {local_path}")
        encoded = _encode_drive_path(remote_path)
        size = local_path.stat().st_size

        if size <= SIMPLE_UPLOAD_LIMIT:
            url = f"{GRAPH_BASE}/me/drive/root:/{encoded}:/content"
            data = local_path.read_bytes()
            resp = self.session.put(
                url,
                headers=self._headers({"Content-Type": "application/octet-stream"}),
                data=data,
                timeout=max(self.timeout_sec, 60.0),
            )
            if resp.status_code in (401, 403):
                raise OneDriveAuthError(f"OneDrive upload unauthorized ({resp.status_code}): {resp.text}")
            resp.raise_for_status()
            return resp.json()

        sess_url = f"{GRAPH_BASE}/me/drive/root:/{encoded}:/createUploadSession"
        sess_resp = self.session.post(
            sess_url,
            headers=self._headers({"Content-Type": "application/json"}),
            json={"item": {"@microsoft.graph.conflictBehavior": "replace"}},
            timeout=self.timeout_sec,
        )
        if sess_resp.status_code in (401, 403):
            raise OneDriveAuthError(f"OneDrive upload session unauthorized ({sess_resp.status_code}): {sess_resp.text}")
        sess_resp.raise_for_status()
        upload_url = sess_resp.json()["uploadUrl"]

        last_item: Dict[str, Any] = {}
        with local_path.open("rb") as fh:
            offset = 0
            while offset < size:
                chunk = fh.read(CHUNK_SIZE)
                if not chunk:
                    break
                end = offset + len(chunk) - 1
                chunk_resp = self.session.put(
                    upload_url,
                    headers={
                        "Content-Length": str(len(chunk)),
                        "Content-Range": f"bytes {offset}-{end}/{size}",
                    },
                    data=chunk,
                    timeout=max(self.timeout_sec, 60.0),
                )
                chunk_resp.raise_for_status()
                if chunk_resp.content:
                    last_item = chunk_resp.json()
                offset += len(chunk)
        return last_item

    def create_link(self, *args, **kwargs) -> str:
        """Explicit guardrail blocking anonymous 'Anyone with the link' creation."""
        scope = str(kwargs.get("scope") or "").lower()
        if scope == "anonymous" or not kwargs:
            raise OneDrivePolicyError(
                "Anonymous ('Anyone with the link') sharing is strictly disabled by Kubyn security policy. "
                "Use `grant_specific_people_view_access(item_id, recipients)` instead."
            )
        raise OneDrivePolicyError("Use `grant_specific_people_view_access(item_id, recipients)` for recipient-only access.")

    def grant_specific_people_view_access(
        self,
        item_id: str,
        recipients: UnionStrSeq,
        send_invitation: bool = False,
        message: str = "Kubyn QA Evidence - View Only",
        fallback_web_url: str = "",
    ) -> str:
        """
        Grants View ('read') permission strictly to explicit recipients via Microsoft Graph `/invite`.
        Requires recipient sign-in (`requireSignIn=True`) and NEVER enables anonymous sharing.
        """
        emails = normalize_recipients(recipients)
        invite_url = f"{GRAPH_BASE}/me/drive/items/{item_id}/invite"
        payload = {
            "recipients": [{"email": email} for email in emails],
            "requireSignIn": True,
            "sendInvitation": bool(send_invitation),
            "roles": ["read"],
            "message": message,
        }
        resp = self.session.post(
            invite_url,
            headers=self._headers({"Content-Type": "application/json"}),
            json=payload,
            timeout=self.timeout_sec,
        )
        if resp.status_code == 401:
            raise OneDriveAuthError(f"OneDrive invite unauthorized: {resp.text}")
        if resp.status_code == 403:
            raise OneDrivePolicyError(
                f"OneDrive policy denied Specific People invite permission (HTTP 403): {resp.text}"
            )
        resp.raise_for_status()
        data = resp.json()

        # Verify no write/edit or anonymous permission slipped in
        entries = data.get("value") or []
        share_url = ""
        for entry in entries:
            roles = [str(r).lower() for r in (entry.get("roles") or [])]
            if any(r in ("write", "owner") for r in roles):
                raise OneDrivePolicyError(f"Unexpected elevated permission roles returned: {roles}")
            link_obj = entry.get("link") or {}
            if str(link_obj.get("scope") or "").lower() == "anonymous":
                raise OneDrivePolicyError("Unexpected anonymous scope returned by OneDrive; rejected.")
            if not share_url and link_obj.get("webUrl"):
                share_url = str(link_obj["webUrl"]).strip()

        if not share_url:
            item_resp = self.session.get(
                f"{GRAPH_BASE}/me/drive/items/{item_id}?select=id,webUrl",
                headers=self._headers(),
                timeout=self.timeout_sec,
            )
            if item_resp.status_code == 200:
                share_url = str(item_resp.json().get("webUrl") or "").strip()

        if not share_url and fallback_web_url:
            share_url = fallback_web_url.strip()

        if not share_url:
            raise RuntimeError(f"OneDrive invite succeeded but no item webUrl was returned for item {item_id}.")
        return share_url

    @staticmethod
    def verify_unauthorized_access_blocked(
        url: str,
        timeout_sec: float = 12.0,
        session: Optional[requests.Session] = None,
    ) -> Dict[str, Any]:
        """
        Verifies using an unauthenticated HTTP session (no OneDrive cookies) that the URL
        requires authentication and does NOT expose the file anonymously.
        """
        sess = session or requests.Session()
        try:
            resp = sess.get(url, allow_redirects=True, timeout=timeout_sec)
            final_url = str(resp.url or url)
            low_final = final_url.lower()
            requires_login = resp.status_code in (401, 403) or any(
                marker in low_final
                for marker in (
                    "login.live.com",
                    "login.microsoftonline.com",
                    "oauth20_authorize",
                    "accessdenied",
                )
            )
            return {
                "url": url,
                "final_url": final_url,
                "status_code": resp.status_code,
                "requires_login_or_denied": requires_login,
                "anonymous_leak_detected": not requires_login and resp.status_code == 200,
            }
        except Exception as exc:
            return {
                "url": url,
                "final_url": "",
                "status_code": 0,
                "requires_login_or_denied": False,
                "anonymous_leak_detected": False,
                "error": str(exc),
            }


class CloudEvidenceManager:
    """Coordinates authenticated OneDrive upload, Specific-People view permissions, and Excel linking."""

    def __init__(
        self,
        project_root: Path = PROJECT_ROOT,
        registry_path: Path = DEFAULT_REGISTRY_PATH,
        remote_root: str = "Kubyn_QA_Evidence",
        client: Optional[OneDriveGraphClient] = None,
        recipients: UnionStrSeq = None,
    ):
        self.project_root = Path(project_root).resolve()
        self.registry_path = Path(registry_path)
        self.remote_root = remote_root.strip("/") or "Kubyn_QA_Evidence"
        self.client = client or OneDriveGraphClient()
        env_recip = os.environ.get("KUBYN_ONEDRIVE_RECIPIENTS", "").strip()
        self.recipients: List[str] = normalize_recipients(recipients or env_recip) if (recipients or env_recip) else []
        self.records: Dict[str, CloudLinkRecord] = self._load_registry()

    def _load_registry(self) -> Dict[str, CloudLinkRecord]:
        if not self.registry_path.is_file():
            return {}
        try:
            raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
            out: Dict[str, CloudLinkRecord] = {}
            for k, v in (raw.get("links") or raw).items():
                if not isinstance(v, dict) or not v.get("share_url"):
                    continue
                scope = str(v.get("scope") or "users").lower()
                if scope == "anonymous":
                    # Never load or apply legacy anonymous entries
                    continue
                out[str(k)] = CloudLinkRecord(
                    rel_path=str(v.get("rel_path") or k),
                    sha256=str(v.get("sha256") or ""),
                    share_url=str(v["share_url"]),
                    recipients=list(v.get("recipients") or []),
                    item_id=str(v.get("item_id") or ""),
                    web_url=str(v.get("web_url") or ""),
                    scope=scope,
                    link_type=str(v.get("link_type") or "view"),
                    require_sign_in=bool(v.get("require_sign_in", True)),
                    remote_path=str(v.get("remote_path") or ""),
                    uploaded_at=str(v.get("uploaded_at") or ""),
                    verified_authorized=bool(v.get("verified_authorized", False)),
                    verified_unauthorized_blocked=bool(v.get("verified_unauthorized_blocked", False)),
                )
            return out
        except Exception:
            return {}

    def save_registry(self) -> Path:
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": "2.0",
            "sharing_mode": "specific_people_view_only",
            "require_sign_in": True,
            "anonymous_links_allowed": False,
            "remote_root": self.remote_root,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "links": {k: v.to_dict() for k, v in sorted(self.records.items())},
        }
        self.registry_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return self.registry_path

    def _rel_key(self, file_path: Path) -> str:
        resolved = file_path.resolve()
        try:
            return resolved.relative_to(self.project_root).as_posix()
        except ValueError:
            return resolved.as_posix()

    def build_valid_link_map(self, base_dirs: Optional[Sequence[Path]] = None) -> Dict[str, str]:
        """Returns {relative_posix_or_abs_posix: share_url} only for non-anonymous SHA-256-matched items."""
        link_map: Dict[str, str] = {}
        roots = [self.project_root] + [Path(d).resolve() for d in (base_dirs or [])]
        for key, rec in self.records.items():
            if rec.scope == "anonymous" or not rec.recipients:
                continue
            if not rec.share_url.lower().startswith(("http://", "https://")):
                continue
            resolved: Optional[Path] = None
            cand = Path(key)
            if cand.is_absolute() and cand.is_file():
                resolved = cand.resolve()
            else:
                for r in roots:
                    p = (r / cand).resolve()
                    if p.is_file():
                        resolved = p
                        break
            if resolved is None:
                continue
            if rec.sha256 and _sha256_file(resolved) != rec.sha256:
                continue
            link_map[key] = rec.share_url
            link_map[resolved.as_posix()] = rec.share_url
        return link_map

    def upload_and_share_file(
        self,
        local_path: Path,
        recipients: UnionStrSeq = None,
        force_reupload: bool = False,
        send_invitation: bool = False,
    ) -> CloudLinkRecord:
        if not self.client.has_token:
            raise OneDriveAuthError("OneDrive authentication is required before uploading or updating evidence links.")
        target_recipients = normalize_recipients(recipients if recipients is not None else self.recipients)

        resolved = local_path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Evidence file missing: {local_path}")
        rel_key = self._rel_key(resolved)
        digest = _sha256_file(resolved)

        existing = self.records.get(rel_key)
        if (
            existing
            and not force_reupload
            and existing.sha256 == digest
            and sorted(existing.recipients) == target_recipients
            and existing.scope == "users"
            and existing.share_url
        ):
            return existing

        remote_rel = rel_key.lstrip("/")
        if ":" in remote_rel:
            remote_rel = resolved.name
        remote_path = f"{self.remote_root}/{remote_rel}"

        item = self.client.upload_file(resolved, remote_path)
        item_id = str(item.get("id") or "")
        if not item_id:
            raise RuntimeError(f"OneDrive upload did not return item id for {rel_key}: {item}")

        fallback_web = str(item.get("webUrl") or "")
        share_url = self.client.grant_specific_people_view_access(
            item_id=item_id,
            recipients=target_recipients,
            send_invitation=send_invitation,
            fallback_web_url=fallback_web,
        )
        rec = CloudLinkRecord(
            rel_path=rel_key,
            sha256=digest,
            share_url=share_url,
            recipients=target_recipients,
            item_id=item_id,
            web_url=fallback_web,
            scope="users",
            link_type="view",
            require_sign_in=True,
            remote_path=remote_path,
            uploaded_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            verified_authorized=False,
            verified_unauthorized_blocked=False,
        )
        self.records[rel_key] = rec
        self.save_registry()
        return rec

    def collect_workbook_evidence_files(
        self,
        workbook_paths: Iterable[Path],
    ) -> Tuple[List[Path], List[str]]:
        import openpyxl

        mgr = ExcelHyperlinkManager(base_dirs=[self.project_root])
        found: List[Path] = []
        seen = set()
        locked: List[str] = []

        for xlsx in workbook_paths:
            if not xlsx.is_file() or xlsx.name.startswith("~$"):
                continue
            try:
                wb = openpyxl.load_workbook(xlsx, read_only=True)
            except PermissionError:
                locked.append(str(xlsx))
                continue
            extra_dirs = ExcelHyperlinkManager._candidate_base_dirs(xlsx.parent)
            try:
                for ws in wb.worksheets:
                    for row in ws.iter_rows(values_only=True):
                        for val in row:
                            if not isinstance(val, str):
                                continue
                            for cand in mgr.extract_path_candidates(val):
                                res = mgr.resolve_evidence_path(cand, extra_base_dirs=extra_dirs)
                                if res is not None and res not in seen:
                                    seen.add(res)
                                    found.append(res)
            finally:
                wb.close()
        return found, locked

    def sync_workbooks_to_cloud(
        self,
        reports_dir: Path,
        recipients: UnionStrSeq = None,
        upload_all_evidence: bool = False,
        send_invitation: bool = False,
        progress_cb: Optional[Callable[[int, int, Path], None]] = None,
    ) -> Dict[str, Any]:
        if not self.client.has_token:
            raise OneDriveAuthError("OneDrive authentication is required before uploading or updating Excel reports.")
        target_recipients = normalize_recipients(recipients if recipients is not None else self.recipients)

        workbooks = sorted(
            p for p in Path(reports_dir).rglob("*.xlsx") if not p.name.startswith("~$")
        )
        files, locked = self.collect_workbook_evidence_files(workbooks)
        if upload_all_evidence:
            ev_dir = self.project_root / "evidence"
            if ev_dir.exists():
                seen = set(files)
                for f in sorted(ev_dir.rglob("*")):
                    if f.is_file() and f.resolve() not in seen:
                        seen.add(f.resolve())
                        files.append(f.resolve())

        uploaded_new = 0
        reused_cached = 0
        errors: List[Dict[str, str]] = []
        for idx, f in enumerate(files, 1):
            if progress_cb:
                progress_cb(idx, len(files), f)
            rel_key = self._rel_key(f)
            digest = _sha256_file(f)
            prev = self.records.get(rel_key)
            if (
                prev
                and prev.sha256 == digest
                and sorted(prev.recipients) == target_recipients
                and prev.scope == "users"
                and prev.share_url
            ):
                reused_cached += 1
                continue
            try:
                self.upload_and_share_file(
                    f,
                    recipients=target_recipients,
                    send_invitation=send_invitation,
                )
                uploaded_new += 1
            except (OneDriveAuthError, OneDrivePolicyError):
                raise
            except Exception as exc:
                errors.append({"file": rel_key, "error": str(exc)})

        link_map = self.build_valid_link_map()
        audits: List[Dict[str, Any]] = []
        for wb_path in workbooks:
            audit = ExcelHyperlinkManager.apply_to_workbook_file(
                wb_path,
                base_dirs=[self.project_root],
                cloud_links=link_map,
            )
            audits.append(audit.to_dict())

        return {
            "sharing_mode": "specific_people_view_only",
            "recipients": target_recipients,
            "total_files": len(files),
            "uploaded_new": uploaded_new,
            "reused_cached": reused_cached,
            "errors": errors,
            "locked_workbooks": locked,
            "workbook_audits": audits,
        }


def load_active_cloud_links(
    registry_path: Path = DEFAULT_REGISTRY_PATH,
    project_root: Path = PROJECT_ROOT,
    base_dirs: Optional[Sequence[Path]] = None,
) -> Dict[str, str]:
    """Convenience loader returning valid Specific-People cloud links if present."""
    if not Path(registry_path).is_file():
        return {}
    mgr = CloudEvidenceManager(project_root=project_root, registry_path=registry_path)
    return mgr.build_valid_link_map(base_dirs=base_dirs)


def _cli() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Kubyn OneDrive Specific-People Evidence Sharing Manager")
    parser.add_argument("--check", action="store_true", help="Inspect OneDrive token and cached link registry status.")
    parser.add_argument("--device-login", action="store_true", help="Authenticate via Microsoft Graph OAuth Device Code flow.")
    parser.add_argument("--client-id", default=os.environ.get("KUBYN_ONEDRIVE_CLIENT_ID", ""), help="Azure App Client ID.")
    parser.add_argument("--tenant-id", default=os.environ.get("KUBYN_ONEDRIVE_TENANT_ID", "common"), help="Tenant ID (common, consumers, or org tenant).")
    parser.add_argument("--recipients", default=os.environ.get("KUBYN_ONEDRIVE_RECIPIENTS", ""), help="Comma-separated recipient email addresses granted View access.")
    parser.add_argument("--sync-reports", action="store_true", help="Upload referenced evidence, grant Specific People View access, and update Excel links.")
    parser.add_argument("--upload-all", action="store_true", help="Also upload unreferenced files under evidence/.")
    parser.add_argument("--send-invitation", action="store_true", help="Send Microsoft email invitation notifications to recipients.")
    parser.add_argument("--verify-unauth", action="store_true", help="Verify unauthenticated requests are blocked from viewing links.")
    parser.add_argument("--reports-dir", default=str(PROJECT_ROOT / "reports" / "excel"), help="Directory of Excel workbooks.")
    args = parser.parse_args()

    client = OneDriveGraphClient()

    if args.device_login:
        if not args.client_id:
            print("ERROR: --client-id (or KUBYN_ONEDRIVE_CLIENT_ID) is required for --device-login.")
            return 2
        client.authenticate_device_code(client_id=args.client_id, tenant_id=args.tenant_id)
        print("SUCCESS: Authenticated via Device Code and saved OneDrive token.")

    mgr = CloudEvidenceManager(client=client, recipients=args.recipients or None)

    if args.check:
        print(json.dumps({
            "has_token": client.has_token,
            "sharing_mode": "specific_people_view_only",
            "anonymous_links_allowed": False,
            "configured_recipients": mgr.recipients,
            "registry_exists": mgr.registry_path.is_file(),
            "cached_links_count": len(mgr.records),
            "valid_local_matches": len(mgr.build_valid_link_map()) // 2,
        }, indent=2))

    if args.sync_reports:
        if not client.has_token:
            print("BLOCKED: Authenticate first via --device-login or KUBYN_ONEDRIVE_TOKEN.")
            return 2
        if not mgr.recipients:
            print("BLOCKED: Provide explicit recipient emails via --recipients or KUBYN_ONEDRIVE_RECIPIENTS.")
            return 2
        summary = mgr.sync_workbooks_to_cloud(
            Path(args.reports_dir),
            recipients=mgr.recipients,
            upload_all_evidence=args.upload_all,
            send_invitation=args.send_invitation,
        )
        print(json.dumps(summary, indent=2))

    if args.verify_unauth:
        checked = []
        for k, rec in sorted(mgr.records.items()):
            res = OneDriveGraphClient.verify_unauthorized_access_blocked(rec.share_url)
            rec.verified_unauthorized_blocked = bool(res.get("requires_login_or_denied")) and not bool(res.get("anonymous_leak_detected"))
            checked.append({"rel_path": k, **res})
        mgr.save_registry()
        print(json.dumps({
            "total": len(checked),
            "blocked_without_auth": sum(1 for c in checked if c.get("requires_login_or_denied")),
            "anonymous_leaks": sum(1 for c in checked if c.get("anonymous_leak_detected")),
            "results": checked,
        }, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
