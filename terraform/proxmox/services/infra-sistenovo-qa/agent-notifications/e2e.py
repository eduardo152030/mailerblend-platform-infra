#!/usr/bin/env python3
"""Hermetic CT637 acceptance for #314; uses synthetic identities/content only."""
from __future__ import annotations

import http.cookiejar
import http.cookiejar as cookiejar
import http.client as http_client
import concurrent.futures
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
from agent_notifications.contract import normalize, request_hash
from agent_notifications.repository import enqueue, RateLimitExceeded
from agent_notifications.worker import (
    LeaseLost, cleanup_retention, claim, finish_success, recover_interrupted,
)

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


def monitoring_headers():
    return {"Authorization": f"Bearer {os.environ['AGENT_NOTIFICATIONS_MONITORING_TOKEN']}"}


def payload(event="TASK_COMPLETED", agent="codex", key=None, summary="Synthetic acceptance"):
    notification_id = str(uuid4())
    return {
        "notification_id": notification_id,
        "occurrence_id": notification_id, "idempotency_key": key or uuid4().hex,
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


def n8n_db_connect():
    return psycopg.connect(f"postgresql://agent_n8n:{os.environ['AGENT_QA_N8N_DB_PASSWORD']}@n8n-postgres:5432/agent_n8n_qa")


def http_text(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read().decode(), dict(response.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode(), dict(exc.headers)


def http_raw(url, data, headers, chunked=False):
    body = data if isinstance(data, bytes) else data.encode()
    request = urllib.request.Request(url, data=body, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read().decode(), dict(response.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode(), dict(exc.headers)


def body_rejection(call, allowed):
    try:
        code = call()
    except urllib.error.URLError as exc:
        if not isinstance(exc.reason, OSError) or exc.reason.errno not in {32, 104}:
            raise
        code = "connection_reset"
    assert code in allowed, code
    return code


def http_chunked(url, data, headers):
    connection = http_client.HTTPConnection("agent-api", 8000, timeout=25)
    connection.request("POST", "/internal/agent-notifications/v1/notifications", body=data, headers={**headers, "Transfer-Encoding": "chunked"}, encode_chunked=True)
    response = connection.getresponse()
    raw = response.read().decode()
    connection.close()
    return response.status, raw, dict(response.getheaders())


def insert_fixture(body, status="QUEUED", lease_expired=False, sending=False):
    leased = "now()-interval '2 minutes'" if lease_expired else "NULL"
    next_attempt = "now()+interval '1 hour'" if status == "QUEUED" else "now()"
    with db_connect() as conn:
        conn.execute(f"""
            INSERT INTO agent_notifications.requests(
                notification_id,agent_name,idempotency_key,request_hash,project_name,task_id,
                event_type,status,payload,leased_until,next_attempt_at
            ) VALUES (%s,'codex',%s,'0','agent-notifications-qa','qa-314','TASK_PROGRESS',
                      %s,%s::jsonb,{leased},{next_attempt})
        """, (body["notification_id"], body["idempotency_key"], status, json.dumps(body)))
        if sending:
            conn.execute("""
                INSERT INTO agent_notifications.attempts(notification_id,attempt_number,operation,outcome)
                VALUES (%s,1,'MESSAGE','SENDING')
            """, (body["notification_id"],))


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
    # Unique per run: the deterministic auto idempotency key must not collide
    # with previous suite runs, or the CLI would receive a stale duplicate.
    marker = "FULL-REPORT-END-MARKER-" + uuid4().hex
    report.write_text("# Complete synthetic report\n" + "line\n" * 3000 + marker, encoding="utf-8")
    env = os.environ.copy()
    env.update({"AGENT_NOTIFY_URL": N8N, "AGENT_NOTIFY_TOKEN": KEYS["codex"]})
    command = [
        "python", "/usr/local/bin/agent-notify", "--agent", "codex",
        "--project", "agent-notifications-qa", "--task-id", "qa-full-report",
        "--event", "TASK_COMPLETED", "--title", "Synthetic full report",
        "--occurrence-id", "cli-report-" + uuid4().hex,
        "--report-file", str(report), "--wait", "--timeout", "60",
    ]
    result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=90)
    assert result.returncode == 0, f"CLI exit {result.returncode}: {result.stdout[:400]} {result.stderr[:200]}"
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
    body["delivery_format"] = "TEXT"
    send(body)
    delivered = wait(body["notification_id"], timeout=35)
    messages = [r for r in mock_state()["requests"] if r["method"] == "sendMessage"]
    assert len(messages) >= 3 and len(delivered["telegram_message_ids"]) == len(messages)
    assert all(len(r["text"]) <= 4096 for r in messages)
    assert "Section 29" in messages[-1]["text"]
    return {"fragments": len(messages), "message_ids": delivered["telegram_message_ids"]}


def case_retry_and_duplicate_prevention():
    control([{"status": 429, "body": {"ok": False, "error_code": 429, "description": "Too Many Requests", "parameters": {"retry_after": 1}}}], reset=True)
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
    # Expired lease without SENDING: the live periodic loop must recover it.
    body = payload(summary="Recover expired lease without restarting worker")
    insert_fixture(body, status="PROCESSING", lease_expired=True)
    delivered = wait(body["notification_id"], timeout=20)
    # Expired lease after SENDING is ambiguous, never blindly retried.
    ambiguous = payload(summary="Recover expired sending lease as unknown")
    insert_fixture(ambiguous, status="PROCESSING", lease_expired=True, sending=True)
    unknown = wait(ambiguous["notification_id"], expected="DELIVERY_UNKNOWN", timeout=20)
    assert unknown["attempt_count"] == 0 or unknown["attempt_count"] == 1
    # Invalid 503 is ambiguous; valid Telegram 503 envelope may be retried.
    control([{"status": 503, "body": {}}], reset=True)
    invalid = payload(summary="Invalid 503 response")
    send(invalid)
    invalid_state = wait(invalid["notification_id"], expected="DELIVERY_UNKNOWN")
    assert invalid_state["attempt_count"] == 1
    control([{"status": 503, "body": {"ok": False, "error_code": 503, "description": "Unavailable"}}], reset=True)
    valid = payload(summary="Valid 503 rejection followed by success")
    send(valid)
    valid_state = wait(valid["notification_id"], timeout=20)
    assert valid_state["attempt_count"] == 2
    # Two recovery actors and an old worker must not overwrite the new lease.
    fenced = payload(summary="Fencing after concurrent recovery")
    insert_fixture(fenced)
    db = SessionLocal()
    try:
        db.execute(text("UPDATE agent_notifications.requests SET next_attempt_at=now() WHERE notification_id=:id"), {"id": fenced["notification_id"]})
        old = dict(claim(db, Settings.load()))
        db.commit()
        db.execute(text("UPDATE agent_notifications.requests SET leased_until=now()-interval '2 minutes' WHERE notification_id=:id"), {"id": fenced["notification_id"]})
        db.commit()
    finally:
        db.close()
    def recover_actor():
        session = SessionLocal()
        try:
            return recover_interrupted(session)
        finally:
            session.close()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        recoveries = list(pool.map(lambda _: recover_actor(), range(2)))
    assert sum(item["retrying"] for item in recoveries) == 1
    db = SessionLocal()
    try:
        try:
            finish_success(db, old, "MESSAGE", 1, "old-worker-message", False)
            raise AssertionError("stale worker completed without LeaseLost")
        except LeaseLost:
            pass
    finally:
        db.close()
    fenced_state = wait(fenced["notification_id"])
    assert "old-worker-message" not in fenced_state["telegram_message_ids"]
    return {
        "periodic_recovery_message_ids": delivered["telegram_message_ids"],
        "ambiguous_recovery": True, "invalid_503_unknown": True,
        "valid_503_attempts": valid_state["attempt_count"],
        "concurrent_recoveries": recoveries, "stale_fencing_rejected": True,
        "fenced_message_ids": fenced_state["telegram_message_ids"],
    }


def case_rate_limit():
    # Warm reruns compress the suite below one minute; drain the sliding
    # per-agent window so the burst observes exactly the 30/minute ceiling.
    time.sleep(62)
    def submit(index):
        body, _ = normalize(payload(agent="kimi", summary="Concurrent PostgreSQL rate fixture"))
        body["occurrence_id"] = f"rate-{index}"
        db = SessionLocal()
        try:
            enqueue(db, body, request_hash(body), 0, 30)
            return 202
        except RateLimitExceeded:
            db.rollback()
            return 429
        finally:
            db.close()
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        codes = list(pool.map(submit, range(45)))
    assert codes.count(202) == 30 and codes.count(429) == 15, {code: codes.count(code) for code in set(codes)}
    body = payload(agent="kimi", summary="Rate response through n8n")
    code, raw, headers = http_raw(N8N + "/notifications", json.dumps(body), {**agent_headers("kimi"), "Content-Type": "application/json"})
    lower = {key.lower(): value for key, value in headers.items()}
    assert code == 429 and lower.get("retry-after") == "60", {"code": code, "headers": lower}
    return {"accepted": codes.count(202), "rate_limited": codes.count(429), "n8n_429_retry_after": lower.get("retry-after")}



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


def case_handoff_dedup():
    control(reset=True)
    body = payload(summary="Stable occurrence across authorized agents")
    code, first = send(body, agent="codex", via_n8n=True)
    assert code == 202
    delivered = wait(body["notification_id"], agent="codex")
    count = len(mock_state()["requests"])
    handoff = dict(body)
    handoff["agent"] = "kimi"
    handoff["idempotency_key"] = "handoff-different-agent-key"
    code, second = send(handoff, agent="kimi", via_n8n=True)
    assert code == 200 and second.get("duplicate") is True
    assert second["notification"]["notification_id"] == delivered["notification_id"]
    time.sleep(1)
    assert len(mock_state()["requests"]) == count
    changed = dict(handoff); changed["summary"] = "different content for same occurrence"
    code, _ = send(changed, agent="kimi", via_n8n=True)
    assert code == 409
    concurrent_body = payload(summary="Concurrent cross-agent occurrence")
    def handoff_send(agent):
        item = dict(concurrent_body); item["agent"] = agent; item["idempotency_key"] = f"handoff-{agent}-{uuid4().hex}"
        return send(item, agent=agent, via_n8n=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        concurrent_results = list(pool.map(handoff_send, ["codex", "kimi"]))
    assert sorted(code for code, _ in concurrent_results) == [200, 202], concurrent_results
    accepted = next(body for code, body in concurrent_results if code == 202)["notification"]
    wait(concurrent_body["notification_id"], agent=accepted["agent"])
    return {"handoff_duplicate": True, "concurrent_handoff_duplicate": True, "original_notification_id": delivered["notification_id"], "extra_telegram_calls": 0}


def case_occurrence_identity_and_handoff():
    control(reset=True)
    first = payload("CUSTOM_MESSAGE", agent="cline", summary="First independent custom message")
    second = payload("CUSTOM_MESSAGE", agent="cline", summary="Second independent custom message")
    first.pop("task_id"); second.pop("task_id")
    code, _ = send(first, agent="cline", via_n8n=True); assert code == 202
    wait(first["notification_id"], agent="cline")
    code, _ = send(second, agent="cline", via_n8n=True); assert code == 202
    wait(second["notification_id"], agent="cline")
    count = len(mock_state()["requests"])
    code, replay = send(second, agent="cline", via_n8n=True)
    assert code == 200 and replay.get("duplicate") is True
    assert len(mock_state()["requests"]) == count
    conflicting = payload("CUSTOM_MESSAGE", agent="cline", key=second["idempotency_key"], summary="Different payload, same agent key")
    conflicting.pop("task_id")
    code, _ = send(conflicting, agent="cline", via_n8n=True); assert code == 409

    control([{"delay": 3}], reset=False)
    pending = payload(agent="codex", summary="Pending delivery recovered by authorized handoff")
    code, accepted = send(pending, agent="codex", via_n8n=True); assert code == 202
    handoff = dict(pending); handoff["agent"] = "kimi"; handoff["idempotency_key"] = "authorized-handoff-recovery"
    code, recovered = send(handoff, agent="kimi", via_n8n=True)
    assert code == 200 and recovered.get("duplicate") is True
    assert recovered["notification"]["notification_id"] == pending["notification_id"]
    intruder = dict(handoff); intruder["agent"] = "intruder"
    code, denied = http(DIRECT + "/notifications", intruder, direct_headers("intruder", "unauthorized-synthetic"))
    assert code == 401 and "notification" not in denied
    status_probe = {"agent": "intruder", "notification_id": pending["notification_id"]}
    code, denied_status = http(DIRECT + "/status", status_probe, direct_headers("intruder", "unauthorized-synthetic"))
    assert code == 401 and "notification" not in denied_status, (code, denied_status)
    wait(pending["notification_id"], agent="codex")

    interrupted = payload(agent="codex", summary="PENDING persisted before interrupted POST")
    # No POST occurs before this point: the durable notification_id survives the interruption.
    code, _ = send(interrupted, agent="codex"); assert code == 202
    wait(interrupted["notification_id"], agent="codex")
    resumed = dict(interrupted); resumed["agent"] = "kimi"; resumed["idempotency_key"] = "resumed-after-interruption"
    code, resumed_receipt = send(resumed, agent="kimi")
    assert code == 200 and resumed_receipt.get("duplicate") is True
    control([], reset=False)
    return {"independent_custom_messages": 2, "replay_duplicate": True, "idempotency_conflict_preserved": True,
            "authorized_handoff_recovered": True, "unauthorized_handoff_and_status": 401,
            "interrupted_before_post_recovered": True}


def case_body_limits():
    body = payload(summary="Oversized direct request")
    body["full_result"] = "x" * 2_300_000
    direct_code = body_rejection(
        lambda: http_raw(DIRECT + "/notifications", json.dumps(body), {**direct_headers(), "Content-Type": "application/json"})[0],
        {422, "connection_reset"},
    )
    body["full_result"] = "x" * 2_300_000
    chunked_code = body_rejection(
        lambda: http_chunked(DIRECT + "/notifications", json.dumps(body).encode(), {**direct_headers(), "Content-Type": "application/json"})[0],
        {422, "connection_reset"},
    )
    code = body_rejection(
        lambda: http_raw(DIRECT + "/notifications", b'{"event":', {**direct_headers(), "Content-Type": "application/json"})[0],
        {422, "connection_reset"},
    )
    malformed_code = code
    # Invalid Content-Length is rejected by HTTP parsing or the contract, never 500.
    connection = http_client.HTTPConnection("agent-api", 8000, timeout=20)
    connection.putrequest("POST", "/internal/agent-notifications/v1/notifications")
    for key, value in {**direct_headers(), "Content-Type": "application/json", "Content-Length": "invalid"}.items():
        connection.putheader(key, value)
    connection.endheaders(b"{}")
    response = connection.getresponse(); response.read(); connection.close()
    assert response.status in {400, 422}
    # n8n gateway is independently capped at 3 MiB.
    body["full_result"] = "x" * 3_300_000
    code = body_rejection(
        lambda: http_raw(N8N + "/notifications", json.dumps(body), {**agent_headers(), "Content-Type": "application/json"})[0],
        {413, 500, "connection_reset"},
    )
    with db_connect() as conn:
        assert conn.execute("SELECT count(*) FROM agent_notifications.requests WHERE notification_id=%s", (body["notification_id"],)).fetchone()[0] == 0
    return {"direct_oversized": direct_code, "chunked_oversized": chunked_code, "malformed": malformed_code,
            "invalid_content_length": response.status, "n8n_oversized": code}


def case_readiness_and_metrics():
    code, raw_health, _ = http_text(DIRECT + "/health", monitoring_headers())
    health = json.loads(raw_health)
    assert code == 200 and health["checks"]["postgresql"] and health["checks"]["worker_heartbeat"]
    for key in ("queue_depth", "oldest_pending_age_seconds", "failed", "delivery_unknown"):
        assert key in health["metrics"]
    code, metrics, _ = http_text(DIRECT + "/metrics", monitoring_headers())
    assert code == 200 and "eva_agent_notifications_queue_depth" in metrics and "eva_agent_notifications_ready 1" in metrics
    with db_connect() as conn:
        conn.execute("UPDATE agent_notifications.worker_state SET heartbeat_at=now()-interval '1 hour' WHERE id='worker'")
    code, raw_stale, _ = http_text(DIRECT + "/health", monitoring_headers())
    stale = json.loads(raw_stale)
    assert code == 503 and stale["ok"] is False
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        code, raw_health, _ = http_text(DIRECT + "/health", monitoring_headers())
        health = json.loads(raw_health)
        if code == 200:
            break
        time.sleep(0.5)
    assert code == 200
    return {"ready": True, "stale_heartbeat_rejected": True, "metrics_exposed": True}


def case_n8n_status_and_primary_conflicts():
    body = payload(summary="n8n status propagation fixture")
    code, first = send(body, via_n8n=True)
    assert code == 202, code
    wait(body["notification_id"])
    code, duplicate = send(body, via_n8n=True)
    assert code == 200 and duplicate.get("duplicate") is True
    code, _ = send(payload(), via_n8n=True, token="invalid-synthetic-token")
    assert code == 401
    changed = dict(body); changed["summary"] = "conflict through n8n"
    code, _ = send(changed, via_n8n=True)
    assert code == 409
    primary = dict(body); primary["idempotency_key"] = "different-key-for-same-uuid"; primary["occurrence_id"] = "different-occurrence"
    code, _ = send(primary, via_n8n=True)
    assert code == 409
    invalid = payload(); invalid["chat_id"] = 999
    code, _ = send(invalid, via_n8n=True)
    assert code == 422
    invalid_uuid = payload(); invalid_uuid["notification_id"] = "not-a-uuid"
    code, _ = send(invalid_uuid, via_n8n=True)
    assert code == 422
    invalid_types = payload(); invalid_types["event"] = []
    code, _ = send(invalid_types, via_n8n=True)
    assert code == 422
    return {"accepted": 202, "duplicate": 200, "unauthorized": 401,
            "idempotency_conflict": 409, "primary_conflict": 409, "invalid_payload": 422}


def case_auto_long_document():
    control(reset=True)
    body = payload(summary="Automatic long report as document")
    body["full_result"] = "x" * 13000
    send(body)
    delivered = wait(body["notification_id"])
    assert delivered["document_message_id"]
    messages = [r for r in mock_state()["requests"] if r["method"] == "sendMessage" and body["notification_id"] in r.get("text", "")]
    documents = [r for r in mock_state()["requests"] if r["method"] == "sendDocument" and r.get("filename") == "eva-full-result.txt"]
    assert len(messages) == 1 and len(documents) == 1
    return {"summary_messages": 1, "document_message_id": delivered["document_message_id"]}


def case_n8n_persistence_and_redaction():
    body = payload(summary="token=raw-n8n-secret-before-eva-redaction")
    send(body, via_n8n=True); wait(body["notification_id"])
    with db_connect() as conn:
        stored = conn.execute("SELECT payload::text FROM agent_notifications.requests WHERE notification_id=%s", (body["notification_id"],)).fetchone()[0]
    with n8n_db_connect() as n8n_db:
        settings_row = n8n_db.execute("SELECT settings FROM workflow_entity WHERE name='AI Agent Notifications - EVA Telegram'").fetchone()[0]
        execution_count = n8n_db.execute("SELECT count(*) FROM execution_entity").fetchone()[0]
    assert "raw-n8n-secret-before-eva-redaction" not in stored
    assert "raw-n8n-secret-before-eva-redaction" not in json.dumps(mock_state())
    assert settings_row["saveDataSuccessExecution"] == "none" and settings_row["saveDataErrorExecution"] == "none"
    assert settings_row["saveManualExecutions"] is False and execution_count == 0, execution_count
    return {"n8n_execution_rows": execution_count, "raw_secret_not_persisted": True}


def case_identity_display_names():
    """Issue #333: rendered payloads show authenticated logical agent identity."""
    control(reset=True)
    expected = {"kimi": "KIMI_MOONSHOT_AI", "mac-ai": "MCA", "codex": "Codex"}

    def send_identity(body, agent):
        # 429 means the request was NOT enqueued; wait out the sliding
        # per-agent window (the rate-limit case bursts 30 kimi inserts).
        for _ in range(2):
            code, response = send(body, agent=agent, via_n8n=True)
            if code != 429:
                return code, response
            time.sleep(65)
        return code, response

    for agent, display in expected.items():
        body = payload(agent=agent, summary=f"Identity display acceptance for {agent}")
        body["title"] = f"Identity {agent}"
        code, response = send_identity(body, agent)
        assert code in {200, 202} and response.get("ok"), f"enqueue {agent}: {code}"
        wait(body["notification_id"], agent=agent)
    legacy = payload("CUSTOM_MESSAGE", agent="cline", summary="Legacy identity acceptance")
    legacy.pop("task_id")
    code, _ = send(legacy, agent="cline", via_n8n=True)
    assert code == 202
    wait(legacy["notification_id"], agent="cline")
    report_body = payload(agent="codex", summary="Identity report summary")
    report_body["report"] = {"name": "identity-report.md", "content": "# Synthetic identity report\n"}
    code, _ = send(report_body, agent="codex")
    assert code == 202
    wait(report_body["notification_id"], agent="codex")
    # Anti-spoofing: no caller-supplied display labels, no cross-agent impersonation.
    spoof = payload(agent="codex")
    spoof["display_name"] = "SPOOFED-AGENT-LABEL"
    code, _ = http(DIRECT + "/notifications", spoof, direct_headers("codex"))
    assert code == 422, code
    masquerade = payload(agent="codex")
    code, _ = send(masquerade, agent="codex", token=KEYS["kimi"])
    assert code == 401, code
    mismatch = payload(agent="kimi")
    code, _ = http(DIRECT + "/notifications", mismatch, direct_headers("codex", KEYS["codex"]))
    assert code == 403, code
    state = mock_state()
    texts = "\n".join(r.get("text", "") for r in state["requests"] if r["method"] == "sendMessage")
    for agent, display in expected.items():
        assert f"Agent: {display}" in texts, f"{agent} display missing"
        assert f"Identity {agent}" in texts
    assert "Agent: cline (legacy, unattributed)" in texts
    assert "SPOOFED-AGENT-LABEL" not in texts
    assert "Agent: cline\n" not in texts
    raws = "\n".join(r.get("raw", "") for r in state["requests"] if r["method"] == "sendDocument")
    assert f"EVA full report · Codex · {report_body['notification_id']}" in raws
    return {"identities": expected, "legacy": "cline (legacy, unattributed)",
            "caption_document": True, "spoof_422": True, "impersonation_401": True, "mismatch_403": True}


def main():
    record("n8n isolated bootstrap and workflow activation", bootstrap_n8n)
    record("TASK_COMPLETED and status through n8n", case_completed_via_n8n)
    record("TASK_FAILED, TASK_BLOCKED and PR_CREATED", case_failed_blocked_pr)
    record("agent-notify CLI and complete Markdown document", case_cli_and_full_report)
    record("message above Telegram limit", case_long_message)
    record("429 retry, idempotency and conflicting payload", case_retry_and_duplicate_prevention)
    record("cross-agent handoff deduplication", case_handoff_dedup)
    record("occurrence identity and authorized handoff recovery", case_occurrence_identity_and_handoff)
    record("unauthorized, destination rejection and redaction", case_auth_destination_and_redaction)
    record("persistent request, delivery and attempts", case_persistence)
    record("streaming body limits and malformed requests", case_body_limits)
    record("periodic recovery, concurrent fencing and ambiguous 5xx", case_recovery_and_unknown_outcome)
    record("concurrent PostgreSQL rate limiting and n8n 429", case_rate_limit)
    record("operational readiness, heartbeat and Prometheus metrics", case_readiness_and_metrics)
    record("n8n HTTP status propagation and primary conflicts", case_n8n_status_and_primary_conflicts)
    record("automatic long report document", case_auto_long_document)
    record("n8n execution non-persistence and redaction", case_n8n_persistence_and_redaction)
    record("30-day content and 90-day metadata retention", case_retention)
    record("authenticated identity display names (#333)", case_identity_display_names)
    summary = {"issue": 314, "identity_issue": 333, "review_round": "review-01", "project": "agent-notifications-qa", "mode": "hermetic-synthetic",
               "passed": sum(r["result"] == "PASS" for r in RESULTS),
               "failed": sum(r["result"] == "FAIL" for r in RESULTS), "cases": RESULTS}
    path = pathlib.Path(os.environ.get("RESULT_PATH", "/results/evidence.json"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"passed": summary["passed"], "failed": summary["failed"], "evidence": str(path)}))
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
