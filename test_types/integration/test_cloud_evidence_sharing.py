# -*- coding: utf-8 -*-
"""
test_types/integration/test_cloud_evidence_sharing.py
Verifies OneDrive OAuth Device Code flow, Specific-People View-Only ('read') sharing,
strict prohibition of anonymous ('Anyone with the link') sharing, recipient-only
verification, SHA-256 + recipient-list cache invalidation, and Excel formatting-preserving
hyperlink updates.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import openpyxl
import pytest
from openpyxl.styles import Font, PatternFill
from PIL import Image

from reports import (
    CloudEvidenceManager,
    ExcelHyperlinkManager,
    OneDriveAuthError,
    OneDriveGraphClient,
    OneDrivePolicyError,
)


def _mock_response(status_code: int, payload=None, text: str = "", url: str = "https://onedrive.live.com/?id=ITEM-123", headers=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.url = url
    resp.headers = headers or {"Content-Type": "text/html"}
    resp.json.return_value = payload if payload is not None else {}
    resp.text = text or (json.dumps(payload) if payload is not None else "")
    resp.content = resp.text.encode("utf-8")
    resp.raise_for_status = MagicMock()
    if status_code >= 400:
        resp.raise_for_status.side_effect = RuntimeError(f"HTTP {status_code}")
    return resp


def test_device_code_authentication_saves_token(tmp_path: Path):
    sess = MagicMock()
    sess.post.side_effect = [
        _mock_response(200, {
            "device_code": "DEV-CODE-999",
            "user_code": "ABCD-1234",
            "verification_uri": "https://microsoft.com/devicelogin",
            "interval": 1,
            "message": "Open https://microsoft.com/devicelogin and enter ABCD-1234",
        }),
        _mock_response(400, {"error": "authorization_pending"}),
        _mock_response(200, {
            "access_token": "graph-access-tok",
            "refresh_token": "graph-refresh-tok",
            "expires_in": 3600,
            "scope": "Files.ReadWrite offline_access User.Read",
        }),
    ]

    token_file = tmp_path / "onedrive_token.json"
    client = OneDriveGraphClient(access_token="", token_path=token_file, session=sess)
    assert client.has_token is False

    seen_prompt = {}

    def _on_prompt(uri, code, msg):
        seen_prompt["uri"] = uri
        seen_prompt["code"] = code

    tok = client.authenticate_device_code(client_id="app-client-123", prompt_callback=_on_prompt, timeout_sec=10)
    assert tok == "graph-access-tok"
    assert client.has_token is True
    assert seen_prompt == {"uri": "https://microsoft.com/devicelogin", "code": "ABCD-1234"}
    assert token_file.is_file()


def test_specific_people_view_sharing_enforced_and_anonymous_strictly_blocked(tmp_path: Path):
    ev_dir = tmp_path / "evidence" / "batchA"
    ev_dir.mkdir(parents=True)
    png = ev_dir / "TC-001_annotated.png"
    Image.new("RGB", (64, 64), (220, 30, 30)).save(png, format="PNG")

    sess = MagicMock()
    sess.put.return_value = _mock_response(201, {"id": "ITEM-123", "webUrl": "https://onedrive.live.com/view/ITEM-123"})
    sess.post.return_value = _mock_response(200, {
        "value": [{
            "id": "PERM-1",
            "roles": ["read"],
            "link": {"webUrl": "https://1drv.ms/i/s!SpecificPeopleView1", "type": "view", "scope": "users"},
        }]
    })

    client = OneDriveGraphClient(access_token="tok-xyz", session=sess)

    # Anonymous link API is disabled at client boundary
    with pytest.raises(OneDrivePolicyError, match="strictly disabled"):
        client.create_link(scope="anonymous")

    # Missing/invalid recipient emails are rejected before upload
    mgr_no_recip = CloudEvidenceManager(project_root=tmp_path, registry_path=tmp_path / "reg.json", client=client)
    with pytest.raises(ValueError, match="Explicit recipient email addresses are required"):
        mgr_no_recip.upload_and_share_file(png)
    assert sess.put.call_count == 0

    # Valid explicit recipients trigger PUT upload + /invite with requireSignIn=True and roles=['read']
    mgr = CloudEvidenceManager(
        project_root=tmp_path,
        registry_path=tmp_path / "reports" / "onedrive_evidence_links.json",
        client=client,
        recipients=["qa.reviewer@kubyn.app", "manager@kubyn.app"],
    )
    rec1 = mgr.upload_and_share_file(png)
    assert rec1.share_url == "https://1drv.ms/i/s!SpecificPeopleView1"
    assert rec1.scope == "users"
    assert rec1.link_type == "view"
    assert rec1.require_sign_in is True
    assert rec1.recipients == ["manager@kubyn.app", "qa.reviewer@kubyn.app"]

    invite_payload = sess.post.call_args.kwargs["json"]
    assert invite_payload["requireSignIn"] is True
    assert invite_payload["roles"] == ["read"]
    assert invite_payload["recipients"] == [
        {"email": "manager@kubyn.app"},
        {"email": "qa.reviewer@kubyn.app"},
    ]

    # Same file + same recipients hits cache without re-uploading
    rec2 = mgr.upload_and_share_file(png)
    assert rec2.share_url == "https://1drv.ms/i/s!SpecificPeopleView1"
    assert sess.put.call_count == 1

    # Adding a new authorized recipient invalidates permission cache cleanly
    sess.post.return_value = _mock_response(200, {
        "value": [{
            "roles": ["read"],
            "link": {"webUrl": "https://1drv.ms/i/s!SpecificPeopleView2", "type": "view", "scope": "users"},
        }]
    })
    rec3 = mgr.upload_and_share_file(png, recipients=["qa.reviewer@kubyn.app", "dev@kubyn.app"])
    assert rec3.share_url == "https://1drv.ms/i/s!SpecificPeopleView2"
    assert sess.put.call_count == 2


def test_sync_workbooks_updates_excel_hyperlinks_to_specific_people_urls_only_after_auth(tmp_path: Path):
    ev_dir = tmp_path / "evidence"
    ev_dir.mkdir(parents=True)
    shot = ev_dir / "BUG-01_annotated.png"
    Image.new("RGB", (80, 80), (200, 10, 10)).save(shot, format="PNG")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Bug Tracker"
    ws.append(["Bug ID", "Status", "Evidence"])
    ws.append(["BUG-01", "FAIL", "evidence/BUG-01_annotated.png"])
    ws.cell(2, 2).fill = PatternFill("solid", fgColor="FEE2E2")
    ws.cell(2, 3).font = Font(name="Segoe UI", size=10, bold=True)

    rep_dir = tmp_path / "reports" / "excel"
    rep_dir.mkdir(parents=True)
    xlsx_path = rep_dir / "bug_report.xlsx"
    wb.save(xlsx_path)

    # Unauthenticated run MUST NOT upload or modify existing Excel file
    no_tok = OneDriveGraphClient(access_token="", token_path=tmp_path / "missing_tok.json")
    mgr_unauth = CloudEvidenceManager(
        project_root=tmp_path,
        registry_path=tmp_path / "reports" / "onedrive_evidence_links.json",
        client=no_tok,
        recipients=["qa@kubyn.app"],
    )
    with pytest.raises(OneDriveAuthError):
        mgr_unauth.sync_workbooks_to_cloud(rep_dir)
    wb_untouched = openpyxl.load_workbook(xlsx_path)
    assert wb_untouched["Bug Tracker"].cell(2, 3).hyperlink is None
    wb_untouched.close()

    # Authenticated run uploads and links to Specific-People View URL while preserving formatting
    sess = MagicMock()
    sess.put.return_value = _mock_response(201, {"id": "ID-PNG"})
    sess.post.return_value = _mock_response(200, {
        "value": [{"roles": ["read"], "link": {"webUrl": "https://1drv.ms/i/s!ScopedView01", "scope": "users"}}]
    })
    auth_client = OneDriveGraphClient(access_token="tok-xyz", session=sess)
    mgr_auth = CloudEvidenceManager(
        project_root=tmp_path,
        registry_path=tmp_path / "reports" / "onedrive_evidence_links.json",
        client=auth_client,
        recipients=["qa@kubyn.app"],
    )
    summary = mgr_auth.sync_workbooks_to_cloud(rep_dir)

    assert summary["sharing_mode"] == "specific_people_view_only"
    assert summary["recipients"] == ["qa@kubyn.app"]
    assert summary["uploaded_new"] == 1

    verify = ExcelHyperlinkManager.verify_workbook_hyperlinks(xlsx_path, base_dirs=[tmp_path])
    assert verify["passed"] is True
    assert verify["cloud_hyperlinks"] == 1
    assert verify["broken_links"] == []

    wb_check = openpyxl.load_workbook(xlsx_path)
    ws_check = wb_check["Bug Tracker"]
    assert ws_check.cell(2, 2).fill.start_color.rgb == "00FEE2E2"
    assert ws_check.cell(2, 3).font.name == "Segoe UI"
    assert ws_check.cell(2, 3).font.bold is True
    assert ws_check.cell(2, 3).hyperlink.target == "https://1drv.ms/i/s!ScopedView01"
    wb_check.close()


def test_unauthorized_unauthenticated_access_check_detects_login_gate_vs_leak():
    sess = MagicMock()
    sess.get.return_value = _mock_response(200, url="https://login.microsoftonline.com/common/oauth2/authorize")
    gated = OneDriveGraphClient.verify_unauthorized_access_blocked("https://1drv.ms/i/s!ScopedView01", session=sess)
    assert gated["requires_login_or_denied"] is True
    assert gated["anonymous_leak_detected"] is False

    sess.get.return_value = _mock_response(200, url="https://public-cdn.example.com/shot.png")
    leaked = OneDriveGraphClient.verify_unauthorized_access_blocked("https://1drv.ms/i/s!AnonLeak", session=sess)
    assert leaked["requires_login_or_denied"] is False
    assert leaked["anonymous_leak_detected"] is True
