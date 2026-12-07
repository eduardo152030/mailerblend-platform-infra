#!/usr/bin/env python3
"""Hermetic CT637 acceptance for #314; uses synthetic identities/content only."""
from __future__ import annotations

import http.cookiejar
import http.cookiejar as cookiejar
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request
from uuid import uuid4

sys.path.insert(0, "/app")
import psycopg
from sqlalchemy import text

from db import SessionLocal
from agent_notifications.security import Settings
from agent_notifications.worker import cleanup_retention, recover_interrupted

DIRECT = "http://agent-api:8000/internal/agent-notifications/v1"
N8N = "http://n8n:5678/webhook/agent-notifications/v1"
GATEWAY = os.environ["AGENT_NOTIFICATIONS_GATEWAY_TOKEN"]
KEYS = json.loads(os.environ["AGENT_NOTIFICATIONS_AGENT_KEYS"])
RESULTS = []


def http(url, payload=None, headers=None, opener=None, method="POST"):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        open_request = opener.open if opener else urllib.request.urlopen
        with open_request(req, timeout=25) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode())
        except Exception:
            body = {"ok": False}
        return exc.code, body


def direct_headers(agent="codex", token=None):
    return {"X-EVA-Agent-Gateway": GATEWAY, "X-Agent-Name": agent, "Authorization": f"Bearer {token or KEYS[agent]}"}


def agent_headers(agent="codex", token=None):
    return {"X-Agent-Name": agent, "Authorization": f"Bearer {token or KEYS[agent]}"}


def payload(event="TASK_COMPLETED", agent="codex", key=None, summary="Synthetic acceptance"):
    return {
        "notification_id": str(uuid4()), "idempotency_key": key or uuid4().hex,
        "agent": agent, "project": "agent-notifications-qa", "task_id": "qa-314",
        "event": event, "severity": "SUCCESS", "title": f"Synthetic {event}",
        "summary": summary, "task_status": "PASS",
        "timestamp": "2026-12-07T20:00:00+00:00",
    }


def send(body, agent="codex", via_n8n=False, token=None):
    base = N8N if via_n8n else DIRECT
    headers = agent_headers(agent, token) if via_n8n else direct_headers(agent, token)
    return http(base + "/notifications", body, headers)


def status(notification_id, agent="codex", via_n8n=False):
    base = N8N if via_n8n else DIRECT
    headers = agent_headers(agent) if via_n8n else direct_headers(agent)
    return http(base + "/status", {"notification_id": notification_id}, headers)


def wait(notification_id, expected="DELIVERED", timeout=25, agent="codex"):
    deadline = time.monotonic() + timeout
    last = {}
    while time.monotonic() < deadline:
        code, body = status(notification_id, agent)
        last = body.get("notification", {})
        if last.get("status") == expected:
            return last
        if last.get("status") in {"FAILED", "DELIVERY_UNKNOWN"} and expected == "DELIVERED":
            break
        time.sleep(0.2)
    raise AssertionError(f"status did not reach {expected}: {last.get('status')} http={code}")


def control(actions=None, reset=False):
    return http("http://mock-telegram:8080/__control", {"actions": actions or [], "reset": reset})


def mock_state():
    return http("http://mock-telegram:8080/__state", method="GET")[1]


def db_connect():
    return psycopg.connect(os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://"))


def bootstrap_n8n():
    deadline = time.monotonic() + 90
    while True:
        try:
            code, _ = http("http://n8n:5678/healthz", method="GET")
            if code == 200:
                break
        except (urllib.error.URLError, OSError, json.JSONDecodeError):
            pass
        if time.monotonic() >= deadline:
            raise AssertionError("n8n did not become ready")
        time.sleep(1)
    rest_deadline = time.monotonic() + 90
    while True:
        try:
            code, _ = http("http://n8n:5678/rest/login", method="GET")
            if code != 404:
                break
        except (urllib.error.URLError, OSError, json.JSONDecodeError):
            pass
        if time.monotonic() >= rest_deadline:
            raise AssertionError("n8n REST routes did not become ready")
        time.sleep(1)
    password = os.environ["AGENT_QA_N8N_OWNER_PASSWORD"]
    jar = cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    setup_code, _ = http("http://n8n:5678/rest/owner/setup", {
        "email": "qa-owner@agent-notifications.test", "firstName": "Synthetic",
        "lastName": "Owner", "password": password,
    }, opener=opener)
    if setup_code not in {200, 201, 400, 409}:
        raise AssertionError(f"n8n owner setup status {setup_code}")
    code, login_response = http("http://n8n:5678/rest/login", {
        "emailOrLdapLoginId": "qa-owner@agent-notifications.test", "password": password,
    }, opener=opener)
    print(json.dumps({"n8n_setup_status": setup_code, "n8n_login_status": code, "cookie_count": len(jar)}))
    assert code == 200, f"n8n login status {code}"
    code, credentials = http("http://n8n:5678/rest/credentials", method="GET", opener=opener)
    assert code == 200, f"n8n credential list status {code}"
    items = credentials if isinstance(credentials, list) else credentials.get("data", [])
    existing = next((item for item in items if item.get("name") == "EVA Agent Notifications Gateway"), None)
    if existing:
        credential_id = existing["id"]
    else:
        code, credential = http("http://n8n:5678/rest/credentials", {
            "name": "EVA Agent Notifications Gateway", "type": "httpHeaderAuth",
            "data": {"name": "X-EVA-Agent-Gateway", "value": GATEWAY},
        }, opener=opener)
        assert code in {200, 201}, f"n8n credential status {code}: {credential}"
        credential_id = credential.get("id") or credential.get("data", {}).get("id")
        assert credential_id, "n8n credential ID missing"
    path = pathlib.Path("/workflows/AI Agent Notifications - EVA Telegram.json")
    raw = path.read_text().replace("__EVA_GATEWAY_CREDENTIAL_ID__", credential_id)
    raw = raw.replace("https://infra-eva.mailerblend.com", "http://agent-api:8000")
    workflow = json.loads(raw)
    workflow["active"] = False
    code, workflows = http("http://n8n:5678/rest/workflows", method="GET", opener=opener)
    assert code == 200, f"n8n workflow list status {code}"
    items = workflows if isinstance(workflows, list) else workflows.get("data", [])
    saved = next((item for item in items if item.get("name") == workflow["name"]), None)
    if saved is None:
        code, saved = http("http://n8n:5678/rest/workflows", workflow, opener=opener)
        assert code in {200, 201}, f"n8n workflow create status {code}: {saved}"
    saved_data = saved.get("data", saved)
    workflow_id = saved_data["id"]
    if saved_data.get("active") is not True:
        activation = {
            "versionId": saved_data["versionId"],
            "name": "QA synthetic activation",
            "description": "Isolated acceptance for issue #314",
        }
        code, response = http(f"http://n8n:5678/rest/workflows/{workflow_id}/activate", activation, opener=opener)
        assert code == 200, f"n8n workflow activation status {code}: {response}"
    return {"workflow_id": workflow_id, "active": True}


def record(name, function):
    try:
        detail = function()
        RESULTS.append({"case": name, "result": "PASS", "detail": detail})
        print(f"PASS {name}")
    except Exception as exc:
        RESULTS.append({"case": name, "result": "FAIL", "error": f"{type(exc).__name__}: {str(exc)[:250]}"})
        print(f"FAIL {name}: {type(exc).__name__}: {str(exc)[:200]}")


def case_completed_via_n8n():
    body = payload()
    code, response = send(body, via_n8n=True)
    assert code in {200, 202} and response.get("ok"), f"n8n enqueue {code}"
    delivered = wait(body["notification_id"])
    assert delivered["telegram_message_ids"], "message ID missing"
    code, view = status(body["notification_id"], via_n8n=True)
    assert code == 200 and view["notification"]["status"] == "DELIVERED"
    return {"notification_id": body["notification_id"], "message_ids": delivered["telegram_message_ids"]}


def case_failed_blocked_pr():
    evidence = {}
    for event in ("TASK_FAILED", "TASK_BLOCKED", "PR_CREATED"):
        body = payload(event)
        if event == "PR_CREATED":
            body["pull_request_url"] = "https://github.com/example/repo/pull/314"
        code, response = send(body, via_n8n=True)
        assert code in {200, 202} and response.get("ok")
        delivered = wait(body["notification_id"])
        evidence[event] = delivered["telegram_message_ids"]
    texts = "\n".join(r.get("text", "") for r in mock_state()["requests"])
    assert "https://github.com/example/repo/pull/314" in texts
    return evidence


def case_cli_and_full_report():
    report = pathlib.Path("/tmp/full-report.md")
    marker = "FULL-REPORT-END-MARKER"
    report.write_text("# Complete synthetic report\n" + "line\n" * 3000 + marker, encoding="utf-8")
    env = os.environ.copy()
    env.update({"AGENT_NOTIFY_URL": N8N, "AGENT_NOTIFY_TOKEN": KEYS["codex"]})
    command = [
        "python", "/usr/local/bin/agent-notify", "--agent", "codex",
        "--project", "agent-notifications-qa", "--task-id", "qa-full-report",
        "--event", "TASK_COMPLETED", "--title", "Synthetic full report",
        "--report-file", str(report), "--wait", "--timeout", "30",
    ]
    result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=40)
    assert result.returncode == 0, f"CLI exit {result.returncode}"
    body = json.loads(result.stdout)
    notification = body["notification"]
    assert notification["status"] == "DELIVERED" and notification["document_message_id"]
    documents = [r for r in mock_state()["requests"] if r["method"] == "sendDocument"]
    assert any(marker in r["raw"] for r in documents), "complete report was not sent"
    return {"notification_id": notification["notification_id"], "document_message_id": notification["document_message_id"]}


def case_long_message():
    control(reset=True)
    body = payload(summary="Long synthetic result")
    body["full_result"] = "\n\n".join(f"Section {i}: " + "x" * 500 for i in range(30))
    send(body)
    delivered = wait(body["notification_id"], timeout=35)
    messages = [r for r in mock_state()["requests"] if r["method"] == "sendMessage"]
    assert len(messages) >= 3 and len(delivered["telegram_message_ids"]) == len(messages)
    assert all(len(r["text"]) <= 4096 for r in messages)
    assert "Section 29" in messages[-1]["text"]
    return {"fragments": len(messages), "message_ids": delivered["telegram_message_ids"]}


def case_retry_and_duplicate_prevention():
    control([{"status": 429, "body": {"ok": False, "description": "Too Many Requests", "parameters": {"retry_after": 1}}}], reset=True)
    body = payload(summary="Retry once then succeed")
    send(body)
    delivered = wait(body["notification_id"], timeout=20)
    assert delivered["attempt_count"] == 2
    count = len(mock_state()["requests"])
    code, duplicate = send(body)
    assert code == 200 and duplicate.get("duplicate") is True
    time.sleep(1)
    assert len(mock_state()["requests"]) == count
    changed = dict(body); changed["summary"] = "conflicting content"
    code, _ = send(changed)
    assert code == 409
    return {"attempts": delivered["attempt_count"], "duplicate_telegram_calls": 0}


def case_auth_destination_and_redaction():
    body = payload()
    code, _ = send(body, token="invalid-synthetic-token")
    assert code == 401
    body = payload(); body["chat_id"] = 999
    code, _ = send(body)
    assert code == 422
    body = payload(summary="Synthetic token=do-not-persist and password:do-not-log")
    send(body)
    wait(body["notification_id"])
    with db_connect() as conn:
        stored = conn.execute("SELECT payload::text,redaction_count FROM agent_notifications.requests WHERE notification_id=%s", (body["notification_id"],)).fetchone()
    assert "do-not-persist" not in stored[0] and stored[1] >= 2
    assert "do-not-persist" not in json.dumps(mock_state())
    return {"unauthorized": 401, "destination_rejected": 422, "redactions": stored[1]}


def case_persistence():
    body = payload(summary="Durable database acceptance")
    send(body); delivered = wait(body["notification_id"])
    with db_connect() as conn:
        row = conn.execute("""
            SELECT agent_name,project_name,task_id,status,attempt_count,message_ids
            FROM agent_notifications.requests WHERE notification_id=%s
        """, (body["notification_id"],)).fetchone()
        attempts = conn.execute("SELECT count(*) FROM agent_notifications.attempts WHERE notification_id=%s", (body["notification_id"],)).fetchone()[0]
    assert row[:4] == ("codex", "agent-notifications-qa", "qa-314", "DELIVERED"), row[:5]
    assert row[4] == 1 and row[5] and attempts == 2, {"row": row[4:], "audit_rows": attempts}
    return {"persisted": True, "attempt_rows": 1, "audit_rows": attempts, "message_ids": delivered["telegram_message_ids"]}


def case_recovery_and_unknown_outcome():
    body = payload(summary="Recover lease before any Telegram request")
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO agent_notifications.requests(
                notification_id,agent_name,idempotency_key,request_hash,project_name,task_id,
                event_type,status,payload,leased_until
            ) VALUES (%s,'codex',%s,'0', 'agent-notifications-qa','qa-314','TASK_PROGRESS',
                      'PROCESSING',%s::jsonb,now()-interval '2 minutes')
        """, (body["notification_id"], body["idempotency_key"], json.dumps(body)))
    db = SessionLocal()
    try:
        recovered = recover_interrupted(db)
    finally:
        db.close()
    assert recovered == {"unknown": 0, "retrying": 1}
    delivered = wait(body["notification_id"])
    control([{"close": True}], reset=True)
    unknown = payload(summary="Synthetic connection loss after request")
    send(unknown)
    state = wait(unknown["notification_id"], expected="DELIVERY_UNKNOWN")
    time.sleep(1)
    assert state["attempt_count"] == 1 and status(unknown["notification_id"])[1]["notification"]["status"] == "DELIVERY_UNKNOWN"
    return {"recovered_message_ids": delivered["telegram_message_ids"], "unknown_not_retried": True}


def case_rate_limit():
    codes = []
    for _ in range(35):
        body = payload(agent="kimi", summary="Synthetic rate-limit fixture")
        code, _ = send(body, agent="kimi")
        codes.append(code)
    assert 429 in codes and 202 in codes
    return {"accepted": codes.count(202), "rate_limited": codes.count(429)}


def case_retention():
    body = payload(summary="Synthetic retention fixture")
    send(body); wait(body["notification_id"])
    settings = Settings.load()
    with db_connect() as conn:
        conn.execute("UPDATE agent_notifications.requests SET created_at=now()-interval '31 days' WHERE notification_id=%s", (body["notification_id"],))
    db = SessionLocal()
    try:
        result = cleanup_retention(db, settings)
    finally:
        db.close()
    with db_connect() as conn:
        stored = conn.execute("SELECT payload FROM agent_notifications.requests WHERE notification_id=%s", (body["notification_id"],)).fetchone()[0]
        assert "summary" not in stored and "title" not in stored
        conn.execute("UPDATE agent_notifications.requests SET created_at=now()-interval '100 days' WHERE notification_id=%s", (body["notification_id"],))
    db = SessionLocal()
    try:
        cleanup_retention(db, settings)
    finally:
        db.close()
    with db_connect() as conn:
        assert conn.execute("SELECT count(*) FROM agent_notifications.requests WHERE notification_id=%s", (body["notification_id"],)).fetchone()[0] == 0
    return result


def main():
    record("n8n isolated bootstrap and workflow activation", bootstrap_n8n)
    record("TASK_COMPLETED and status through n8n", case_completed_via_n8n)
    record("TASK_FAILED, TASK_BLOCKED and PR_CREATED", case_failed_blocked_pr)
    record("agent-notify CLI and complete Markdown document", case_cli_and_full_report)
    record("message above Telegram limit", case_long_message)
    record("429 retry, idempotency and conflicting payload", case_retry_and_duplicate_prevention)
    record("unauthorized, destination rejection and redaction", case_auth_destination_and_redaction)
    record("persistent request, delivery and attempts", case_persistence)
    record("interruption recovery and unknown outcome safety", case_recovery_and_unknown_outcome)
    record("per-agent request rate limit", case_rate_limit)
    record("30-day content and 90-day metadata retention", case_retention)
    summary = {"issue": 314, "project": "agent-notifications-qa", "mode": "hermetic-synthetic",
               "passed": sum(r["result"] == "PASS" for r in RESULTS),
               "failed": sum(r["result"] == "FAIL" for r in RESULTS), "cases": RESULTS}
    path = pathlib.Path(os.environ.get("RESULT_PATH", "/results/evidence.json"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"passed": summary["passed"], "failed": summary["failed"], "evidence": str(path)}))
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
