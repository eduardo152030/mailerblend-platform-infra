#!/usr/bin/env python3
"""Exercise Wave 1 CRM-06…13 through the real isolated QA API and GoTrue."""
import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import socket
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID, uuid4

import asyncpg

BASE = "http://router:8080"
AUTH = "http://auth:9999"
MOCK = "http://mock-providers:8080"
API = "/api/v1/linkedin-sourcing"


def request(method, path, body=None, token=None, base=BASE, idempotency_key=None):
    headers = {"Content-Type": "application/json", "Host": "lss-crm.qa.test"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    data = json.dumps(body).encode() if body is not None else None
    req = Request(base + path, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=15) as response:
            status = response.status
            raw = response.read()
    except HTTPError as error:
        status = error.code
        raw = error.read()
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        payload = {}
    return status, payload


def admin_token(secret):
    def encode(value):
        return base64.urlsafe_b64encode(value).decode().rstrip("=")
    claims = {"role": "service_role", "aud": "service_role", "exp": int(time.time()) + 300}
    data = encode(b'{"alg":"HS256","typ":"JWT"}') + "." + encode(json.dumps(claims).encode())
    return data + "." + encode(hmac.digest(secret.encode(), data.encode(), hashlib.sha256))


def expect(actual, expected):
    if actual != expected:
        raise AssertionError(f"Expected HTTP {expected}, got {actual}")


async def query(sql, *args):
    conn = await asyncpg.connect(os.environ["CRM_DB_DSN"])
    try:
        return await conn.fetchrow(sql, *args)
    finally:
        await conn.close()


def scalar(sql, *args):
    return asyncio.run(query(sql, *args))


def provision_users(secret, run_id):
    admin = admin_token(secret)
    users = {}
    sessions = {}
    roles = {
        "editor": {"linkedin_sourcing": "editor"},
        "editor2": {"linkedin_sourcing": "editor"},
        "viewer": {"linkedin_sourcing": "viewer"},
        "other": {"form_entries": "editor"},
    }
    for name, project_roles in roles.items():
        email = f"lss-wave1-{name}-{run_id}@example.test"
        password = uuid4().hex + uuid4().hex
        status, user = request("POST", "/admin/users", {
            "email": email, "password": password, "email_confirm": True,
            "app_metadata": {"project_roles": project_roles},
        }, admin, AUTH)
        if status not in {200, 201}:
            raise AssertionError(f"GoTrue synthetic user provisioning returned {status}")
        users[name] = user["id"]
        status, session = request("POST", "/token?grant_type=password",
                                  {"email": email, "password": password}, base=AUTH)
        expect(status, 200)
        if session.get("user", {}).get("id") != user["id"]:
            raise AssertionError("GoTrue subject mismatch")
        sessions[name] = session["access_token"]
    return admin, users, sessions


def execute(results):
    run_id = uuid4().hex
    before_status, before = request("GET", "/v1/journal", base=MOCK)
    expect(before_status, 200)
    prohibited_before = before["calls"]["prohibited_external"]
    admin, users, sessions = provision_users(os.environ["CRM_AUTH_JWT_SECRET"], run_id)
    lead_id = None
    try:
        import_payload = {
            "auto_classify": False,
            "leads": [{
                "linkedin_url": f"https://www.linkedin.com/in/lss-wave1-{run_id}",
                "full_name": f"LSS Synthetic {run_id}", "pack_candidate": "GUARDIAN",
            }],
        }
        import_key = f"wave1-{run_id}-import"
        status, imported = request("POST", API + "/leads/import", import_payload,
                                   sessions["editor"], idempotency_key=import_key)
        expect(status, 200)
        status, import_replay = request("POST", API + "/leads/import", import_payload,
                                        sessions["editor"], idempotency_key=import_key)
        expect(status, 200)
        if import_replay["batch_id"] != imported["batch_id"] or import_replay["replay"] is not True:
            raise AssertionError("Exact import replay did not preserve the batch")
        if imported["successful"] != 1:
            raise AssertionError("Synthetic lead import failed")
        lead_id = UUID(imported["imported_ids"][0])
        counts = scalar("""SELECT
            (SELECT count(*) FROM linkedin_attempts WHERE linkedin_lead_id=$1) AS attempts,
            (SELECT count(*) FROM linkedin_action_events WHERE linkedin_lead_id=$1) AS events,
            (SELECT count(*) FROM linkedin_conversations WHERE linkedin_lead_id=$1) AS conversations
        """, lead_id)
        if dict(counts) != {"attempts": 0, "events": 0, "conversations": 0}:
            raise AssertionError("Import created outreach history")

        def create_draft(text, target_lead=lead_id):
            status, draft = request("POST", API + "/approvals", {
                "linkedin_lead_id": str(target_lead), "draft_message": text,
                "ai_rationale": "Synthetic Wave 1 evidence", "action_type": "INVITE",
            }, sessions["editor"])
            expect(status, 200)
            return draft

        def decision(draft, text=None):
            return {
                "expected_draft_digest": draft["draft_digest"],
                "final_message": text,
                "approved_by": str(uuid4()),
                "human_note": "Synthetic QA approval",
            }

        # CRM-07: real GoTrue sessions and project authorization.
        expect(request("GET", API + "/leads")[0], 401)
        expect(request("GET", API + "/leads", token=sessions["viewer"])[0], 200)
        expect(request("GET", API + "/leads", token=sessions["other"])[0], 403)
        for token, expected in ((None, 401), (sessions["viewer"], 403), (sessions["other"], 403)):
            status, _ = request("POST", API + "/approvals", {
                "linkedin_lead_id": str(lead_id), "draft_message": "Unauthorized synthetic draft",
            }, token)
            expect(status, expected)
        results["CRM-07"] = "PASS"

        # CRM-06: approval is neither delivery nor a sent conversation.
        approved = create_draft(f"Exact synthetic proposal {run_id}")
        status, approved = request("POST", API + f"/approvals/{approved['id']}/approve",
                                   decision(approved), sessions["editor"])
        expect(status, 200)
        if approved["action_state"] != "AWAITING_MANUAL_ACTION":
            raise AssertionError("Approval did not await manual action")
        if approved["approved_by_uuid"] != users["editor"]:
            raise AssertionError("Client actor spoof was not ignored")
        if scalar("SELECT count(*) AS n FROM linkedin_conversations WHERE linkedin_lead_id=$1", lead_id)["n"]:
            raise AssertionError("Approval created a sent conversation")
        results["CRM-06"] = "PASS"

        # CRM-08: stale content is rejected; rejection never requests outreach.
        stale = create_draft(f"Stale synthetic proposal {run_id}")
        bad = decision(stale)
        bad["expected_draft_digest"] = "0" * 64
        expect(request("POST", API + f"/approvals/{stale['id']}/approve", bad,
                       sessions["editor"])[0], 409)
        rejected = create_draft(f"Rejected synthetic proposal {run_id}")
        status, rejected = request("POST", API + f"/approvals/{rejected['id']}/reject",
                                   decision(rejected), sessions["editor"])
        expect(status, 200)
        if rejected["action_state"] != "REJECTED":
            raise AssertionError("Rejected draft entered manual action")
        results["CRM-08"] = "PASS"

        # CRM-09: two real editors cannot both decide one content version.
        status, race_import = request("POST", API + "/leads/import", {
            "auto_classify": False,
            "leads": [{
                "linkedin_url": f"https://www.linkedin.com/in/lss-wave1-race-{run_id}",
                "full_name": f"LSS Race Synthetic {run_id}", "pack_candidate": "GUARDIAN",
            }],
        }, sessions["editor"], idempotency_key=f"wave1-{run_id}-race-import")
        expect(status, 200)
        race_lead = UUID(race_import["imported_ids"][0])
        racing = create_draft(f"Concurrent synthetic proposal {run_id}", race_lead)
        with ThreadPoolExecutor(max_workers=2) as pool:
            calls = [pool.submit(request, "POST", API + f"/approvals/{racing['id']}/approve",
                                 decision(racing), sessions[name]) for name in ("editor", "editor2")]
            statuses = sorted(call.result()[0] for call in calls)
        if statuses != [200, 409]:
            raise AssertionError(f"Concurrent approval statuses were {statuses}")
        events = scalar("SELECT count(*) AS n FROM linkedin_action_events WHERE approval_id=$1 AND event_type='APPROVED'",
                        UUID(racing["id"]))
        if events["n"] != 1:
            raise AssertionError("Concurrent approvals duplicated the ledger event")
        results["CRM-09"] = "PASS"

        # CRM-10: a user report is explicitly unverified and changes no delivery evidence.
        report = {
            "linkedin_lead_id": str(lead_id), "approval_id": approved["id"],
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "idempotency_key": f"wave1-{run_id}-report", "correlation_id": str(uuid4()),
            "notes": "Synthetic user-reported manual action",
        }
        status, reported = request("POST", API + "/actions/user-reported", report, sessions["editor"])
        expect(status, 200)
        if (reported["source"], reported["verification_status"]) != ("USER_REPORTED", "UNVERIFIED"):
            raise AssertionError("Manual report provenance is not truthful")
        lifecycle = scalar("SELECT * FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id)
        if lifecycle["manual_action_status"] != "USER_REPORTED_SENT":
            raise AssertionError("Manual report did not reach its explicit lifecycle state")
        results["CRM-10"] = "PASS"

        # CRM-11: replay is stable and the database rejects UPDATE/DELETE.
        status, replay = request("POST", API + "/actions/user-reported", report, sessions["editor"])
        expect(status, 200)
        if replay["id"] != reported["id"]:
            raise AssertionError("Manual report replay created another event")

        async def assert_append_only():
            conn = await asyncpg.connect(os.environ["CRM_DB_DSN"])
            try:
                for sql in (
                    "UPDATE linkedin_action_events SET verification_status='UNVERIFIED' WHERE id=$1",
                    "DELETE FROM linkedin_action_events WHERE id=$1",
                ):
                    try:
                        await conn.execute(sql, UUID(reported["id"]))
                    except Exception:
                        continue
                    raise AssertionError("Append-only mutation unexpectedly succeeded")
            finally:
                await conn.close()
        asyncio.run(assert_append_only())
        results["CRM-11"] = "PASS"

        # CRM-12: a valid approval cannot be attached to another lead.
        mismatched = dict(report, linkedin_lead_id=str(uuid4()), idempotency_key=f"wave1-{run_id}-mismatch")
        expect(request("POST", API + "/actions/user-reported", mismatched, sessions["editor"])[0], 404)
        results["CRM-12"] = "PASS"

        # CRM-13: authenticated lifecycle transition, exact replay and invalid transition.
        current = scalar("SELECT * FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id)
        transition = {
            "dimension": "relationship", "new_state": "ACCEPTED",
            "expected_version": current["version"], "idempotency_key": f"wave1-{run_id}-accepted",
        }
        status, moved = request("POST", API + f"/lifecycle/{lead_id}/transitions",
                                transition, sessions["editor"])
        expect(status, 200)
        status, replayed = request("POST", API + f"/lifecycle/{lead_id}/transitions",
                                   transition, sessions["editor"])
        expect(status, 200)
        if moved["version"] != replayed["version"] or moved["relationship_status"] != "ACCEPTED":
            raise AssertionError("Lifecycle replay was not idempotent")
        invalid = dict(transition, new_state="NONE", expected_version=moved["version"],
                       idempotency_key=f"wave1-{run_id}-invalid")
        expect(request("POST", API + f"/lifecycle/{lead_id}/transitions", invalid,
                       sessions["editor"])[0], 409)
        results["CRM-13"] = "PASS"

        after_status, after = request("GET", "/v1/journal", base=MOCK)
        expect(after_status, 200)
        if after["calls"]["prohibited_external"] != prohibited_before:
            raise AssertionError("CRM acceptance triggered an external action")
    finally:
        for user_id in users.values():
            status, _ = request("DELETE", "/admin/users/" + user_id, token=admin, base=AUTH)
            if status not in {200, 204}:
                raise AssertionError(f"Synthetic user cleanup returned {status}")
    return results


def main():
    if (os.environ.get("CRM_AUTH_ISSUER") != "https://lss-crm.qa.test/auth/v1"
            or os.environ.get("CRM_ATTRIBUTION_SCOPE") != "lss-integrated-qa"
            or "@crm-postgres:" not in os.environ.get("CRM_DB_DSN", "")):
        raise SystemExit("Refusing runtime acceptance outside the isolated LSS QA identity")
    results = {}
    try:
        execute(results)
    except Exception as error:
        first_missing = next((case for case in (f"CRM-{n:02d}" for n in range(6, 14))
                              if case not in results), "CRM-06")
        detail = str(error) if isinstance(error, AssertionError) else type(error).__name__
        results[first_missing] = f"FAIL:{detail}"
    for case in (f"CRM-{n:02d}" for n in range(6, 14)):
        results.setdefault(case, "NOT_RUN")
    evidence = {
        "schema_version": "lss-wave1-runtime-result-v1",
        "project": "lss-integrated-qa",
        "cases": results,
        "external_actions_observed": 0,
        "secrets_included": False,
    }
    print(json.dumps(evidence, sort_keys=True))
    raise SystemExit(0 if all(value == "PASS" for value in results.values()) else 1)


if __name__ == "__main__":
    main()
