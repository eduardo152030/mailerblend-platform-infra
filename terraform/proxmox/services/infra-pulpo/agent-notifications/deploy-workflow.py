#!/usr/bin/env python3
"""Import the versioned workflow through n8n API without embedding secrets."""
from __future__ import annotations

import argparse
import json
import os
import hashlib
import tempfile
import urllib.request
from pathlib import Path


def api(base: str, key: str, method: str, path: str, body=None):
    request = urllib.request.Request(
        base.rstrip("/") + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"X-N8N-API-KEY": key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response) if response.status != 204 else {}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("workflow", type=Path)
    p.add_argument("--activate", action="store_true")
    p.add_argument("--backup-dir", type=Path)
    p.add_argument("--workflow-id", help="Existing environment-specific ID")
    p.add_argument("--sha256", help="Pin the exact release bytes verified in QA")
    args = p.parse_args()
    base = os.environ.get("N8N_API_URL", "")
    key = os.environ.get("N8N_API_KEY", "")
    credential = os.environ.get("N8N_HEADER_AUTH_CREDENTIAL_ID", "")
    if not base or not key or not credential:
        raise SystemExit("N8N_API_URL, N8N_API_KEY and N8N_HEADER_AUTH_CREDENTIAL_ID are required")
    artifact = args.workflow.read_bytes()
    digest = hashlib.sha256(artifact).hexdigest()
    if args.sha256 and args.sha256 != digest:
        raise SystemExit("workflow artifact digest mismatch")
    workflow = json.loads(artifact)
    if workflow.get("name") != "AI Agent Notifications - EVA Telegram":
        raise SystemExit("unexpected workflow identity")
    raw = json.dumps(workflow)
    if raw.count("__EVA_GATEWAY_CREDENTIAL_ID__") != 2:
        raise SystemExit("workflow must contain exactly two credential placeholders")
    eva_base = os.environ.get("EVA_AGENT_NOTIFICATIONS_BASE_URL", "https://infra-eva.mailerblend.com").rstrip("/")
    raw = raw.replace("https://infra-eva.mailerblend.com", eva_base)
    workflow = json.loads(raw.replace("__EVA_GATEWAY_CREDENTIAL_ID__", credential))
    workflow.pop("active", None)
    matches = []
    cursor = None
    while True:
        from urllib.parse import urlencode
        query = urlencode({"limit": 100, **({"cursor": cursor} if cursor else {})})
        page = api(base, key, "GET", f"/workflows?{query}")
        for candidate in page.get("data", []):
            if candidate.get("name") == workflow["name"]:
                matches.append(candidate)
        cursor = page.get("nextCursor")
        if not cursor:
            break
    if args.workflow_id:
        matches = [item for item in matches if item["id"] == args.workflow_id]
        if not matches:
            raise SystemExit("workflow ID does not match the release name")
    if len(matches) > 1:
        raise SystemExit("ambiguous workflow name, specify --workflow-id")
    existing = matches[0] if matches else None
    if existing:
        if not args.backup_dir:
            raise SystemExit("--backup-dir is required before updating an existing workflow")
        current = api(base, key, "GET", f"/workflows/{existing['id']}")
        if current.get("isArchived") or current.get("name") != workflow["name"]:
            raise SystemExit("archived or renamed workflow")
        if all(current.get(field) == value for field, value in workflow.items()):
            saved = dict(current, id=existing["id"])
        else:
            args.backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            with tempfile.NamedTemporaryFile(mode="w", dir=args.backup_dir, prefix="agent-notifications-",
                                             suffix=".json", delete=False) as backup:
                json.dump(current, backup, indent=2)
            saved = api(base, key, "PUT", f"/workflows/{existing['id']}", workflow)
    else:
        saved = api(base, key, "POST", "/workflows", workflow)
    desired = bool(args.activate)
    if bool(saved.get("active")) != desired:
        saved = api(base, key, "POST", f"/workflows/{saved['id']}/{'activate' if desired else 'deactivate'}")
    print(json.dumps({"ok": True, "sha256": digest, "id": saved.get("id"), "name": saved.get("name"), "active": saved.get("active", desired)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
