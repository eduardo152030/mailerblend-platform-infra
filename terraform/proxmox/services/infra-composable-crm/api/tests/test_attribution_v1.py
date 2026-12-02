"""L1 plus local PostgreSQL integration; skips DB tests without a private test socket."""

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import asyncpg
from cryptography.fernet import Fernet
from fastapi import HTTPException
import pytest
import pytest_asyncio

from app.attribution import authority, presentation
from app.attribution.validation import STRUCTURAL, TOUCHES, encoded, sanitize, scoreable_click
from app.routers.v1.intake import (
    AttemptRequest, ClaimRequest, LeadIntakeRequest, attribution_claim, attribution_receipt,
    compute_triage, intake_webform, require_attribution_authority,
)

CONTRACTS = Path(__file__).parents[1] / "app/attribution/contracts"
LIVE_NOW = datetime.now(timezone.utc).replace(microsecond=0)
THREE = ("first_touch", "last_touch", "last_paid_touch")


def snapshot(now=LIVE_NOW, provider="google", field="gclid", suffix="ONE"):
    stamp = now.isoformat()
    value = {"captured_at": stamp, "acquisition": "paid", "provider": provider,
             "utm_source": "test", "utm_medium": "cpc", "utm_campaign": "synthetic",
             "utm_term": "term", "utm_content": "content", "utm_id": "id",
             "landing_url": "https://www.sistenovo.es/contacto"}
    if field:
        value[field] = "TEST_" + suffix
    return {
        "schema_version": 1, **{name: dict(value) for name in THREE},
        "paid_ambiguity_at": None, "first_visit_at": stamp,
        "consent": {"ad_storage": "granted", "analytics_storage": "granted", "ad_user_data": "granted",
            "ad_personalization": "unknown", "microsoft_ad_storage": "granted",
            "updated_at": stamp, "policy_version": "sistenovo-consent-v1",
            "provider_permissions": dict.fromkeys(("google", "microsoft", "meta", "linkedin", "tiktok"), "granted")},
    }


def lead(email="synthetic@example.test", **extra):
    return {"nombre": "Synthetic Company", "email": email, "telefono": "+34612000000",
            "company_size": "2-5", "gdpr_consent": True,
            "form": {"servicio_relacionado": "Cloud y DevOps", "mensaje": "m" * 203,
                     "urgencia": "Durante este mes"}, **extra}


def test_canonical_artifacts_and_vectors():
    schema = CONTRACTS / "SISTENOVO-ATTRIBUTION-SCHEMA-V1.json"
    fixtures = CONTRACTS / "SISTENOVO-ATTRIBUTION-FIXTURES-V1.json"
    assert hashlib.sha256(schema.read_bytes()).hexdigest() == "6c5223f23e8739177ba5701df9d849370cf5e5deadb7a324d0f483d2dfe0a714"
    assert hashlib.sha256(fixtures.read_bytes()).hexdigest() == "64c453e133a47d6ef9c5f49c98fc4c4365b796569503627add5ccb7321b93c75"
    vectors = json.loads(fixtures.read_text())
    assert len(vectors) == 35
    for case in vectors:
        assert STRUCTURAL.is_valid(case["attribution"]) == case["schema_valid"], case["name"]


@pytest.mark.parametrize("provider,field", [
    ("google","gclid"), ("google","gbraid"), ("google","wbraid"), ("microsoft","msclkid"),
    ("meta","fbclid"), ("linkedin","li_fat_id"), ("tiktok","ttclid"),
])
def test_fields_and_unicode(provider, field):
    value = snapshot(provider=provider, field=field)
    value["last_paid_touch"][field] = "A🧪" * 512
    value["last_paid_touch"]["utm_campaign"] = "🧪" * 512
    assert sanitize(value, LIVE_NOW) == value
    value["last_paid_touch"][field] += "Z"
    assert sanitize(value, LIVE_NOW) is None
    value = snapshot(provider=provider, field=field)
    for invalid in ("\x00", "\x1f", "\x7f", "\ud800"):
        value["last_touch"]["utm_term"] = invalid
        assert sanitize(value, LIVE_NOW) is None


def test_ttl_order_urls_ambiguity_and_bytes():
    value = snapshot(LIVE_NOW - timedelta(days=90))
    value["last_touch"]["captured_at"] = LIVE_NOW.isoformat()
    value["consent"]["updated_at"] = LIVE_NOW.isoformat()
    value["last_touch"]["referrer_url"] = "https://user:pass@www.sistenovo.es/contacto?test#hash"
    value["last_touch"]["extra"] = "ignore"
    clean = sanitize(value, LIVE_NOW)
    assert clean["first_touch"] is None and clean["last_paid_touch"] is None
    assert clean["last_touch"]["referrer_url"] == "https://www.sistenovo.es"
    assert "extra" not in clean["last_touch"]
    for bad in ("2026-02-31T12:00:00Z", "2026-01-01T10:00:00", (LIVE_NOW + timedelta(seconds=1)).isoformat()):
        value["last_touch"]["captured_at"] = bad
        assert sanitize(value, LIVE_NOW) is None
    value = snapshot()
    value["last_paid_touch"] = None
    value["paid_ambiguity_at"] = LIVE_NOW.isoformat()
    value["last_touch"] = dict(acquisition="ambiguous_paid", provider=None, captured_at=value["paid_ambiguity_at"])
    clean = sanitize(value, LIVE_NOW)
    assert clean["last_paid_touch"] is None and clean["first_touch"] is None and clean["paid_ambiguity_at"]
    value = snapshot()
    base = len(encoded({**value, "extra": ""}))
    value["extra"] = "a" * (32768 - base)
    assert sanitize(value, LIVE_NOW)
    value["extra"] += "a"
    assert sanitize(value, LIVE_NOW) is None


@pytest_asyncio.fixture
async def pool(monkeypatch):
    socket = os.getenv("PHASE3_PG_SOCKET")
    if not socket:
        pytest.skip("Set PHASE3_PG_SOCKET to an isolated cluster")
    if not socket.startswith("/tmp/"):
        pytest.fail("Only a private temporary PostgreSQL socket is supported")
    p = await asyncpg.create_pool(host=socket, port=int(os.environ["PHASE3_PG_PORT"]),
                                  database="phase3", min_size=1, max_size=4)
    monkeypatch.setenv("CRM_ATTRIBUTION_V1_ENABLED", "1")
    monkeypatch.setenv("CRM_ATTRIBUTION_SCOPE", "sistenovo-qa")
    monkeypatch.setenv("CRM_ATTRIBUTION_PROFILE", "qa")
    monkeypatch.setenv("QA_WEB_ORIGIN", "https://qa.example.test")
    monkeypatch.setenv("CRM_ATTRIBUTION_IDENTITY_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("CRM_FORM_NOTIFICATIONS_ENABLED", "1")
    monkeypatch.setenv("CRM_FORM_NOTIFICATION_RECIPIENTS", "notifications@example.test")
    try:
        yield p
    finally:
        await p.close()


async def setup(conn, key, *, provider="google", granted=True, user_data=False):
    cap = await authority.issue_attempt(conn, key, "sistenovo-qa", LIVE_NOW)
    if granted:
        for purpose in (["ads_attribution", "ads_user_data"] if user_data else ["ads_attribution"]):
            assert await authority.record_evidence(
                conn, key, "sistenovo-qa", provider, purpose, "VERIFIED",
                "sistenovo-consent-v1", "TEST_REFERENCE", "synthetic", LIVE_NOW, LIVE_NOW + timedelta(days=2),
            )
    return cap


async def claim(conn, key, cap, commercial, value=None, change=None):
    req = ClaimRequest(submission_id=key, capability=cap, input_digest="1"*64,
        commercial_digest=change or "2"*64, commercial_payload_digest="3"*64,
        attributed_payload_digest="4"*64 if value else None, commercial=commercial,
        attributed={**commercial, "attribution": value} if value else None)
    return await attribution_claim(req, None, conn)


async def ingest(conn, key, payload, token=None):
    return await intake_webform(LeadIntakeRequest.model_validate(payload), True, conn, key, token)


@pytest.mark.asyncio
async def test_two_forms_same_contact_protected_identity_and_old_response(pool):
    email = f"synthetic-{uuid4().hex}@example.test"
    payload = lead(email)
    forms = []
    async with pool.acquire() as conn:
        for suffix in ("FIRST", "SECOND"):
            key = uuid4()
            cap = await setup(conn, key, user_data=True)
            value = snapshot(suffix=suffix)
            issued = await claim(conn, key, cap, payload, value)
            assert issued["kind"] == "NEW" and issued["selection"] == "ATTRIBUTED"
            result = await ingest(conn, key, {**payload, "attribution": value}, issued["claim"])
            forms.append((result, key, cap))
            replay = await ingest(conn, key, {**payload, "attribution": value}, issued["claim"])
            assert replay["replayed"] and replay["formulario_id"] == result["formulario_id"]
            assert await conn.fetchval(
                "SELECT formulario_id::text FROM oportunidades WHERE id=$1::text::uuid", result["oportunidad_id"]
            ) == result["formulario_id"]
            assert await conn.fetchval(
                "SELECT snapshot->'last_paid_touch'->>'gclid' FROM webform_attribution WHERE submission_id=$1", key
            ) == "TEST_" + suffix
        one, two = forms
        assert one[0]["contact_id"] == two[0]["contact_id"]
        assert one[0]["formulario_id"] != two[0]["formulario_id"]
        assert one[0]["triage"]["breakdown"]["click_id_present"] == 10
        assert await conn.fetchval(
            "SELECT count(*) FROM crm_notifications.form_delivery WHERE formulario_id=$1::text::uuid", one[0]["formulario_id"]
        ) == 1
        await conn.execute("UPDATE contactos SET email=$2 WHERE id=$1::text::uuid", one[0]["contact_id"], f"replacement-{uuid4().hex}@example.test")
        from uuid import UUID
        form_id = UUID(one[0]["formulario_id"])
        assert await authority.original_email(conn, form_id, {"v1": os.environ["CRM_ATTRIBUTION_IDENTITY_KEY"].encode()}, LIVE_NOW) == email
        await authority.suppress(conn, one[1], LIVE_NOW)
        assert await authority.original_email(conn, form_id, {"v1": os.environ["CRM_ATTRIBUTION_IDENTITY_KEY"].encode()}, LIVE_NOW) is None
        assert (await attribution_receipt(AttemptRequest(submission_id=one[1], capability=one[2]), None, conn))["kind"] == "CONFIRMED"
        with pytest.raises(HTTPException, match="409"):
            await ingest(conn, one[1], payload)


@pytest.mark.asyncio
async def test_concurrent_claims_and_submissions(pool):
    key = uuid4()
    email = f"race-{uuid4().hex}@example.test"
    payload = lead(email)
    async with pool.acquire() as conn:
        cap = await setup(conn, key, granted=False)

    async def get_claim():
        async with pool.acquire() as conn:
            return await claim(conn, key, cap, payload, snapshot())

    first, second = await asyncio.gather(get_claim(), get_claim())
    assert {first["kind"], second["kind"]} == {"NEW", "REPLAY"}
    old, active = sorted([first, second], key=lambda item: item["kind"])
    assert active["selection"] == "COMMERCIAL"
    async with pool.acquire() as conn:
        with pytest.raises(HTTPException, match="409"):
            await ingest(conn, key, payload, old["claim"])
        assert await authority.receipt_status(conn, key, "other-tenant", cap, LIVE_NOW) == "NOT_CONCLUSIVE"

    async def send():
        async with pool.acquire() as conn:
            return await ingest(conn, key, payload, active["claim"])

    a, b = await asyncio.gather(send(), send())
    assert a["formulario_id"] == b["formulario_id"]
    assert sum(bool(row.get("replayed")) for row in (a, b)) == 1
    async with pool.acquire() as conn:
        assert (await claim(conn, key, cap, payload, change="a"*64))["kind"] == "CONFLICT"
        assert await conn.fetchval("SELECT count(*) FROM webform_attribution WHERE submission_id=$1", key) == 0


@pytest.mark.asyncio
async def test_expired_claim_rollback_and_purge(pool):
    payload = lead(f"rollback-{uuid4().hex}@example.test")
    async with pool.acquire() as conn:
        key = uuid4()
        cap = await setup(conn, key)
        value = snapshot()
        first = await claim(conn, key, cap, payload, value)
        await conn.execute("UPDATE webform_attribution_attempts SET claim_expires_at=now()-interval '1 second' WHERE submission_id=$1", key)
        with pytest.raises(HTTPException, match="409"):
            await ingest(conn, key, {**payload, "attribution": value}, first["claim"])
        renew = await claim(conn, key, cap, payload, value)
        assert renew["kind"] == "REPLAY"
        for table in ("webform_attribution", "webform_intake_receipts"):
            async with conn.transaction():
                await conn.execute(f"ALTER TABLE {table} ADD CONSTRAINT test_reject_all CHECK (false) NOT VALID")
                with pytest.raises(asyncpg.CheckViolationError):
                    await ingest(conn, key, {**payload, "attribution": value}, renew["claim"])
                assert not await conn.fetchval("SELECT 1 FROM contactos WHERE email=$1", payload["email"])
                await conn.execute(f"ALTER TABLE {table} DROP CONSTRAINT test_reject_all")
        final = await ingest(conn, key, {**payload, "attribution": value}, renew["claim"])
        await authority.purge(conn, LIVE_NOW + timedelta(days=91), 10000)
        assert await conn.fetchval(
            "SELECT snapshot->'last_paid_touch' = 'null' FROM webform_attribution WHERE submission_id=$1", key
        )
        assert await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key)
        assert await conn.fetchval("SELECT 1 FROM formulario_web WHERE id=$1::text::uuid", final["formulario_id"])


def test_service_auth_and_scoring():
    with pytest.raises(HTTPException, match="404"):
        require_attribution_authority("unauthorized")
    plain = compute_triage(LeadIntakeRequest.model_validate(lead()))
    scored = compute_triage(LeadIntakeRequest.model_validate(lead()), verified_click=True)
    assert scored["score"] == plain["score"] + 10
    assert scored["breakdown"]["click_id_present"] == 10
    masked = LeadIntakeRequest.model_validate(lead(utm={"gclid": "TEST_LEGACY"}, attribution={"invalid": True}))
    assert masked.utm is None and compute_triage(masked) == plain

@pytest.mark.asyncio
async def test_http_claim_scope_projection_and_payload_redaction(pool, monkeypatch):
    from httpx import ASGITransport, AsyncClient
    from app.db import get_db
    from app.main import app

    monkeypatch.setenv("CRM_AUTH_ENABLED", "1")
    monkeypatch.setenv("CRM_ATTRIBUTION_AUTHORITY_SECRET", "synthetic-authority-fixture")
    key = uuid4()
    body = lead(f"http-{uuid4().hex}@example.test")
    async with pool.acquire() as conn:
        capability = await setup(conn, key)
        value = snapshot()
        issue = await claim(conn, key, capability, body, value)
        posted = await ingest(conn, key, {**body, "attribution": value}, issue["claim"])
        async def db():
            yield conn

        app.dependency_overrides[get_db] = db
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test.invalid") as client:
                denied = await client.get(f"/v1/oportunidades/{posted['oportunidad_id']}/snapshot")
                assert denied.status_code in {401, 403}
                scoped = {"submission_id": str(key), "capability": capability}
                hidden = await client.post("/v1/intake/internal/attribution/receipt", json=scoped)
                assert hidden.status_code == 404
                approved = await client.post("/v1/intake/internal/attribution/receipt", json=scoped,
                    headers={"X-Attribution-Authority-Secret": "synthetic-authority-fixture"})
                assert approved.json() == {"kind": "CONFIRMED"}
                invalid = await client.post("/v1/intake/internal/attribution/receipt",
                    json={**scoped, "capability": ["TEST_DO_NOT_ECHO"]},
                    headers={"X-Attribution-Authority-Secret": "synthetic-authority-fixture"})
                assert invalid.status_code == 422 and "TEST_DO_NOT_ECHO" not in invalid.text

                import jwt
                issuer = "https://auth.example.test"
                jwt_key = Fernet.generate_key()
                monkeypatch.setenv("CRM_AUTH_JWT_SECRET", jwt_key.decode())
                monkeypatch.setenv("CRM_AUTH_ISSUER", issuer)

                def auth_for(project):
                    return {"Authorization": "Bearer " + jwt.encode({
                        "sub": str(uuid4()), "role": "authenticated", "aud": "authenticated", "iss": issuer,
                        "exp": int(datetime.now(timezone.utc).timestamp()) + 60,
                        "app_metadata": {"project_roles": {project: "viewer"}},
                    }, jwt_key, algorithm="HS256")}

                url = f"/v1/oportunidades/{posted['oportunidad_id']}/snapshot"
                assert (await client.get(url, headers=auth_for("linkedin_sourcing"))).status_code == 403
                allowed = await client.get(url, headers=auth_for("form_entries"))
                assert allowed.status_code == 200
                card = allowed.json()["attribution_v1"]
                assert card["formulario_id"] == posted["formulario_id"]
                assert card["status"] == "VERIFIED"
                assert card["last_paid_touch"]["provider"] == "google"
                assert "gclid" not in json.dumps(card) and capability not in allowed.text
        finally:
            app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_postgres_restore_with_externalized_suppression(pool):
    import hashlib
    import hmac
    import subprocess
    from app.attribution.recovery import RestoreCheckpoint, RestoreNotReady, reconcile_restore
    from tempfile import TemporaryDirectory

    bindir = os.getenv("PHASE3_PG_BIN")
    if not bindir:
        pytest.skip("Set PHASE3_PG_BIN for the isolated restore exercise")
    target = "phase3_restore_" + uuid4().hex
    async with pool.acquire() as conn:
        saved = []
        for case, offset in enumerate((0, 89, 0)):
            key = uuid4()
            cap = await setup(conn, key, user_data=True)
            data = lead(f"restore-{uuid4().hex}@example.test")
            value = snapshot(LIVE_NOW - timedelta(days=offset))
            value["consent"]["updated_at"] = LIVE_NOW.isoformat()
            issued = await claim(conn, key, cap, data, value)
            assert issued["selection"] == "ATTRIBUTED"
            result = await ingest(conn, key, {**data, "attribution": value}, issued["claim"])
            saved.append((key, result["formulario_id"]))
            if case == 2:
                # Model a pre-fix row where neither paid candidate had been removed.
                marker = LIVE_NOW
                older = (marker - timedelta(minutes=2)).isoformat()
                value["first_touch"]["captured_at"] = older
                value["last_paid_touch"] = {"acquisition": "paid", "provider": "microsoft",
                    "captured_at": older, "msclkid": "TEST_RESTORE_AMBIGUITY"}
                value["last_touch"] = {"acquisition": "ambiguous_paid", "provider": None,
                    "captured_at": marker.isoformat()}
                value["first_visit_at"] = older
                value["paid_ambiguity_at"] = marker.isoformat()
                deadlines = {name: (marker + duration).isoformat() for name, duration in (
                    ("general", timedelta(hours=1)), ("google", timedelta(days=3)),
                    ("microsoft", timedelta(days=4)),
                )}
                await conn.execute(
                    "UPDATE webform_attribution SET snapshot=$2::jsonb, evidence_deadlines=$3::jsonb, "
                    "next_expiry_at=$4 WHERE submission_id=$1",
                    key, json.dumps(value), json.dumps(deadlines), marker + timedelta(hours=1),
                )


        env = {**os.environ, "PGHOST": os.environ["PHASE3_PG_SOCKET"], "PGPORT": os.environ["PHASE3_PG_PORT"]}
        def command(name, *args):
            subprocess.run([str(Path(bindir)/name), *args], env=env, check=True, capture_output=True)

        with TemporaryDirectory(dir="/tmp") as directory:
            dump = str(Path(directory)/"synthetic.dump")
            command("pg_dump", "-Fc", "-f", dump, "phase3")
            await authority.suppress(conn, saved[0][0], LIVE_NOW)
            ledger = await conn.fetch("SELECT submission_id,suppressed_at FROM webform_ads_suppression WHERE submission_id=$1", saved[0][0])
            command("createdb", target)
            try:
                command("pg_restore", "-d", target, dump)
                restored = await asyncpg.connect(host=env["PGHOST"], port=int(env["PGPORT"]), database=target)
                try:
                    ledger_path = Path(directory) / "suppression.json"
                    now = LIVE_NOW + timedelta(days=2)
                    checkpoint = RestoreCheckpoint("isolated", "sistenovo-qa", LIVE_NOW, 40, now, 41)
                    signing_key = os.urandom(32)
                    document = {
                        "schema_version": 2, "source": "isolated", "scope": "sistenovo-qa",
                        "backup_at": LIVE_NOW.isoformat(), "covered_through": now.isoformat(),
                        "generated_at": now.isoformat(), "first_sequence": 41, "last_sequence": 41,
                        "entries": [{"sequence": 41, "submission_id": str(entry["submission_id"]),
                                     "suppressed_at": entry["suppressed_at"].isoformat()} for entry in ledger],
                    }

                    def signed(value):
                        ledger_path.write_text(json.dumps(value))
                        return hmac.new(signing_key, ledger_path.read_bytes(), hashlib.sha256).hexdigest()

                    with pytest.raises(RestoreNotReady):
                        await reconcile_restore(restored, ledger_path, "", signing_key, checkpoint, now)
                    for changed in (
                        {**document, "entries": []},
                        {**document, "scope": "different"},
                        {**document, "covered_through": LIVE_NOW.isoformat()},
                        {**document, "entries": [{**document["entries"][0], "sequence": 42}]},
                    ):
                        with pytest.raises(RestoreNotReady):
                            await reconcile_restore(restored, ledger_path, signed(changed), signing_key, checkpoint, now)
                    signature = signed(document)
                    with pytest.raises(RestoreNotReady):
                        await reconcile_restore(restored, ledger_path, "0" * 64, signing_key, checkpoint, now)
                    for _ in range(2):
                        await reconcile_restore(restored, ledger_path, signature, signing_key, checkpoint, now)
                    for key, form_id in saved:
                        assert await restored.fetchval(
                            "SELECT snapshot->'last_paid_touch' = 'null' FROM webform_attribution WHERE submission_id=$1", key
                        )
                        assert not await restored.fetchval(
                            "SELECT 1 FROM webform_original_identity WHERE formulario_id=$1::text::uuid", form_id
                        )
                        assert await restored.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key)
                        assert await restored.fetchval("SELECT 1 FROM formulario_web WHERE id=$1::text::uuid", form_id)
                finally:
                    await restored.close()
            finally:
                command("dropdb", target)

@pytest.mark.asyncio
async def test_loss_then_expiry_or_revocation_and_shorter_window(pool, monkeypatch):
    monkeypatch.setenv("CRM_ATTRIBUTION_PROVIDER_DAYS", '{"google":1}')
    async with pool.acquire() as conn:
        for withdrawn in (False, True):
            key = uuid4()
            cap = await setup(conn, key)
            candidate = snapshot(LIVE_NOW - timedelta(hours=23))
            candidate["consent"]["updated_at"] = LIVE_NOW.isoformat()
            payload = lead(f"window-{uuid4().hex}@example.test")
            first = await claim(conn, key, cap, payload, candidate)
            result = await ingest(conn, key, {**payload, "attribution": candidate}, first["claim"])
            if withdrawn:
                await authority.suppress(conn, key, LIVE_NOW)
                assert not await authority.record_evidence(
                    conn, key, "sistenovo-qa", "google", "ads_attribution", "VERIFIED",
                    "sistenovo-consent-v1", "TEST_REFERENCE", "synthetic", LIVE_NOW, LIVE_NOW + timedelta(days=2),
                )
            else:
                await authority.purge(conn, LIVE_NOW + timedelta(hours=2), 10000)
            # Authenticated receipt can resolve loss without exposing an Ads payload or sending a second form.
            assert (await claim(conn, key, cap, payload))["kind"] == "CONFIRMED"
            assert await conn.fetchval(
                "SELECT snapshot->'last_paid_touch' = 'null' FROM webform_attribution WHERE submission_id=$1", key
            )
            assert await conn.fetchval(
                "SELECT count(*) FROM crm_notifications.form_delivery WHERE formulario_id=$1::text::uuid",
                result["formulario_id"],
            ) == 1

@pytest.mark.asyncio
async def test_scoring_matrix_through_real_intake(pool):
    async with pool.acquire() as conn:
        for name in ("authorized", "absent", "denied", "expired", "ambiguous", "organic", "unsupported", "campaign"):
            key = uuid4()
            cap = await setup(conn, key, granted=name != "denied", provider="meta" if name == "unsupported" else "google")
            value = snapshot(provider="meta", field="fbclid") if name == "unsupported" else snapshot()
            if name == "denied":
                value["consent"]["provider_permissions"]["google"] = "denied"
            if name == "expired":
                value = snapshot(LIVE_NOW - timedelta(days=90))
                value["consent"]["updated_at"] = LIVE_NOW.isoformat()
            if name == "absent":
                value = None
            if name in {"ambiguous", "organic"}:
                value["first_touch"] = value["last_paid_touch"] = None
                value["last_touch"] = dict(acquisition="organic" if name == "organic" else "ambiguous_paid",
                    provider=None, captured_at=LIVE_NOW.isoformat())
                if name == "ambiguous":
                    value["paid_ambiguity_at"] = LIVE_NOW.isoformat()
            if name == "campaign":
                for touch in TOUCHES:
                    del value[touch]["gclid"]
            payload = lead(f"scoring-{uuid4().hex}@example.test")
            issued = await claim(conn, key, cap, payload, value)
            request = {**payload, "attribution": value} if issued["selection"] == "ATTRIBUTED" else payload
            result = await ingest(conn, key, request, issued["claim"])
            triage = result["triage"]
            expected = 70 if name == "authorized" else 60
            assert triage["score"] == expected
            assert triage["lead_tag"] == ("Qualified" if expected == 70 else "Hot")
            breakdown = {"gdpr_consent": 5, "service_intent_high": 20, "message_detail": 20, "urgencia": 15}
            if expected == 70:
                breakdown["click_id_present"] = 10
            assert triage["breakdown"] == breakdown


def test_exact_mapped_campaign_without_click_and_realistic_wire_limit():
    value = snapshot()
    for key in TOUCHES:
        del value[key]["gclid"]
    mapped = sanitize(value, LIVE_NOW, campaigns=(("test", "cpc", "synthetic", "google"),))
    assert mapped["last_paid_touch"] and not scoreable_click(mapped)
    value = snapshot()
    for key in TOUCHES:
        value[key].update(gclid="T", wbraid="T", gbraid="T")
    remaining = 32768 - len(encoded(value))
    for key in TOUCHES:
        for field in ("gclid", "wbraid", "gbraid"):
            count = min(1023, remaining // 4)
            value[key][field] += "🧪" * count
            remaining -= 4 * count
            if remaining < 4:
                value[key][field] += "z" * remaining
                remaining = 0
    assert len(encoded(value)) == 32768 and sanitize(value, LIVE_NOW) == value
    value["last_touch"]["utm_term"] += "x"
    assert sanitize(value, LIVE_NOW) is None


@pytest.mark.asyncio
async def test_confirmed_contract_and_capability_compaction(pool, monkeypatch):
    async with pool.acquire() as conn:
        key = uuid4()
        cap = await setup(conn, key)
        payload = lead(f"compaction-{key}@example.test")
        reservation = await claim(conn, key, cap, payload)
        result = await ingest(conn, key, payload, reservation["claim"])
        assert await claim(conn, key, cap, payload) == {
            "kind": "CONFIRMED",
            "response": {"contact_id": result["contact_id"], "triage": result["triage"], "replayed": True},
        }
        assert await authority.receipt_status(conn, key, "sistenovo-qa", cap, LIVE_NOW) == "CONFIRMED"
        for _ in range(2):
            assert await authority.close_expired_capabilities(conn, LIVE_NOW + timedelta(hours=2), 1) <= 1
        while await authority.close_expired_capabilities(conn, LIVE_NOW + timedelta(hours=2)):
            pass
        assert await authority.receipt_status(conn, key, "sistenovo-qa", cap, LIVE_NOW) == "NOT_CONCLUSIVE"
        assert await conn.fetchval(
            "SELECT capability_digest IS NULL AND input_digest IS NULL FROM webform_attribution_attempts WHERE submission_id=$1", key,
        )
        monkeypatch.setenv("CRM_ATTRIBUTION_V1_ENABLED", "false")
        assert await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key)


@pytest.mark.asyncio
async def test_operational_deadline_and_wrong_identity_key(pool):
    async with pool.acquire() as conn:
        key = uuid4()
        cap = await setup(conn, key, granted=False)
        for purpose, minutes in (("ads_attribution", 30), ("ads_user_data", 15)):
            assert await authority.record_evidence(
                conn, key, "sistenovo-qa", "google", purpose, "VERIFIED",
                "sistenovo-consent-v1", "TEST_REFERENCE", "synthetic", LIVE_NOW,
                LIVE_NOW + timedelta(minutes=minutes),
            )
        payload = lead(f"deadline-{key}@example.test")
        value = snapshot()
        for touch in TOUCHES:
            value[touch]["landing_url"] = authority.qa_origin() + "/contacto"
        issued = await claim(conn, key, cap, payload, value)
        assert issued["selection"] == "ATTRIBUTED"
        result = await ingest(conn, key, {**payload, "attribution": value}, issued["claim"])
        form_id = result["formulario_id"]
        assert await conn.fetchval(
            "SELECT snapshot->'last_paid_touch'->>'landing_url' FROM webform_attribution WHERE submission_id=$1", key,
        ) == value["last_paid_touch"]["landing_url"]
        assert await authority.original_email(conn, form_id, {}, LIVE_NOW) is None
        assert await authority.original_email(conn, form_id, {"v1": b"wrong"}, LIVE_NOW) is None
        await authority.purge(conn, LIVE_NOW + timedelta(minutes=20), 10000)
        assert not await conn.fetchval(
            "SELECT 1 FROM webform_original_identity WHERE formulario_id=$1::text::uuid", form_id,
        )
        assert await conn.fetchval(
            "SELECT next_expiry_at FROM webform_attribution WHERE submission_id=$1", key,
        ) == LIVE_NOW + timedelta(minutes=30)
        await authority.purge(conn, LIVE_NOW + timedelta(minutes=30), 10000)
        assert await conn.fetchval(
            "SELECT snapshot->'last_paid_touch' = 'null' FROM webform_attribution WHERE submission_id=$1", key,
        )


@pytest.mark.parametrize("origin", ["https://www.sistenovo.es", "https://www.sistenovo.es:8443"])
def test_qa_origin_rejects_production(monkeypatch, origin):
    monkeypatch.setenv("QA_WEB_ORIGIN", origin)
    assert authority.qa_origin() is None


@pytest.mark.asyncio
async def test_identity_acl_with_distinct_database_roles(pool):
    ordinary = "ordinary_" + uuid4().hex
    protected = "protected_" + uuid4().hex
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(f'CREATE ROLE "{ordinary}" NOLOGIN')
            await conn.execute(f'CREATE ROLE "{protected}" NOLOGIN')
            try:
                async with conn.transaction():
                    await conn.execute(f'SET LOCAL ROLE "{ordinary}"')
                    with pytest.raises(asyncpg.InsufficientPrivilegeError):
                        async with conn.transaction():
                            await conn.fetch("SELECT encrypted_email FROM webform_original_identity")
                    await conn.execute("RESET ROLE")
                await conn.execute(f'GRANT SELECT(encrypted_email) ON webform_original_identity TO "{protected}"')
                await conn.execute(f'SET LOCAL ROLE "{protected}"')
                await conn.fetch("SELECT encrypted_email FROM webform_original_identity LIMIT 0")
                with pytest.raises(asyncpg.InsufficientPrivilegeError):
                    async with conn.transaction():
                        await conn.fetch("SELECT * FROM webform_original_identity")
            finally:
                await conn.execute("RESET ROLE")
                await conn.execute(f'DROP OWNED BY "{protected}"')
                await conn.execute(f'DROP ROLE "{ordinary}", "{protected}"')


@pytest.mark.parametrize("provider,field", [("google", "gclid"), ("microsoft", "msclkid")])
@pytest.mark.parametrize("offset,survives", [(-1, False), (0, False), (1, True)])
def test_expiring_ambiguity_cannot_restore_an_earlier_paid_touch(provider, field, offset, survives):
    marker = LIVE_NOW - timedelta(seconds=2)
    value = snapshot(marker + timedelta(seconds=offset), provider=provider, field=field)
    value["paid_ambiguity_at"] = marker.isoformat()
    value["last_touch"] = {"acquisition": "organic", "provider": None, "captured_at": LIVE_NOW.isoformat()}
    live = authority.live_attribution(value, LIVE_NOW, {}, {
        "general": LIVE_NOW.isoformat(),
        provider: (LIVE_NOW + timedelta(days=1)).isoformat(),
    })
    assert live["paid_ambiguity_at"] is None
    assert (live["last_paid_touch"] is not None) == survives
    assert (live["first_touch"] is not None) == survives


@pytest.mark.asyncio
async def test_bootstrap_http_persists_only_digest(pool, monkeypatch):
    from app.main import app
    from app.db.pool import get_db
    from httpx import ASGITransport, AsyncClient

    monkeypatch.setenv("CRM_ATTRIBUTION_AUTHORITY_SECRET", "synthetic-authority-fixture")
    async with pool.acquire() as conn:
        async def db():
            yield conn

        app.dependency_overrides[get_db] = db
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test.invalid") as client:
                url = "/v1/intake/internal/attribution/bootstrap"
                assert (await client.post(url)).status_code == 404
                response = await client.post(url, json={"scope": "untrusted"},
                    headers={"X-Attribution-Authority-Secret": "synthetic-authority-fixture"})
                assert response.status_code == 200
                value = response.json()
                from uuid import UUID
                key = UUID(value["submission_id"])
                attempt = await conn.fetchrow("SELECT * FROM webform_attribution_attempts WHERE submission_id=$1", key)
                assert attempt["source_scope"] == "sistenovo-qa"
                assert bytes(attempt["capability_digest"]) == authority.digest(value["capability"])
                assert not await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key)
        finally:
            app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_purge_removes_older_paid_touch_before_dropping_ambiguity(pool):
    async with pool.acquire() as conn:
        key = uuid4()
        cap = await setup(conn, key)
        payload = lead(f"ambiguity-{key}@example.test")
        value = snapshot(LIVE_NOW - timedelta(seconds=10))
        reservation = await claim(conn, key, cap, payload, value)
        await ingest(conn, key, {**payload, "attribution": value}, reservation["claim"])
        value["paid_ambiguity_at"] = LIVE_NOW.isoformat()
        value["last_touch"] = {"acquisition": "organic", "provider": None, "captured_at": LIVE_NOW.isoformat()}
        deadlines = {"general": LIVE_NOW.isoformat(), "google": (LIVE_NOW + timedelta(days=1)).isoformat()}
        await conn.execute(
            """UPDATE webform_attribution SET snapshot=$2::jsonb, evidence_deadlines=$3::jsonb,
               next_expiry_at=$4 WHERE submission_id=$1""", key, json.dumps(value), json.dumps(deadlines), LIVE_NOW,
        )
        await authority.purge(conn, LIVE_NOW)
        row = json.loads(await conn.fetchval("SELECT snapshot::text FROM webform_attribution WHERE submission_id=$1", key))
        assert not row["paid_ambiguity_at"]
        assert not any(row[touch] for touch in TOUCHES)
        assert await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key)


@pytest.mark.parametrize("provider,field,baseline,candidate", [
    ("google", "gclid", 70, 70), ("google", "gbraid", 60, 70), ("google", "wbraid", 60, 70),
    ("microsoft", "msclkid", 70, 70), ("meta", "fbclid", 70, 60),
    ("linkedin", "li_fat_id", 70, 60), ("tiktok", "ttclid", 60, 60),
])
def test_adr22_click_scoring(provider, field, baseline, candidate):
    from app.routers.v1.intake import compute_triage
    from app.attribution.validation import scoreable_click
    legacy = compute_triage(LeadIntakeRequest.model_validate(lead(utm={field: "TEST_MATRIX"})))
    eligible = sanitize(snapshot(provider=provider, field=field), LIVE_NOW)
    v1 = compute_triage(LeadIntakeRequest.model_validate(lead()), verified_click=scoreable_click(eligible))
    assert (legacy["score"], v1["score"]) == (baseline, candidate)
    for result, score in ((legacy, baseline), (v1, candidate)):
        assert result["lead_tag"] == ("Qualified" if score == 70 else "Hot")
        assert result["breakdown"].get("click_id_present", 0) == score - 60


@pytest.mark.asyncio
async def test_active_reservation_rejects_ingress_with_flag_off(pool, monkeypatch):
    async with pool.acquire() as conn:
        key = uuid4()
        cap = await setup(conn, key, granted=False)
        payload = lead(f"flag-off-{key}@example.test")
        issued = await claim(conn, key, cap, payload)
        monkeypatch.setenv("CRM_ATTRIBUTION_V1_ENABLED", "0")
        for token in (None, issued["claim"]):
            with pytest.raises(HTTPException, match="409"):
                await ingest(conn, key, payload, token)
        assert not await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key)
        assert await conn.fetchval(
            "SELECT claim_digest IS NOT NULL FROM webform_attribution_attempts WHERE submission_id=$1", key,
        )
        monkeypatch.setenv("CRM_ATTRIBUTION_V1_ENABLED", "1")
        result = await ingest(conn, key, payload, issued["claim"])
        assert result["contact_id"]


@pytest.mark.asyncio
async def test_identity_write_rotation_and_explicit_read_versions(pool, monkeypatch):
    first_key = os.environ["CRM_ATTRIBUTION_IDENTITY_KEY"].encode()
    second_key = Fernet.generate_key()
    async with pool.acquire() as conn:
        forms = []
        for version, material in (("v1", first_key), ("v2", second_key)):
            monkeypatch.setenv("CRM_ATTRIBUTION_IDENTITY_KEY_VERSION", version)
            monkeypatch.setenv("CRM_ATTRIBUTION_IDENTITY_KEY", material.decode())
            key = uuid4()
            cap = await setup(conn, key, user_data=True)
            email = f"rotate-{key}@example.test"
            payload, value = lead(email), snapshot()
            issued = await claim(conn, key, cap, payload, value)
            result = await ingest(conn, key, {**payload, "attribution": value}, issued["claim"])
            forms.append((result["formulario_id"], email, version))
        for form, email, version in forms:
            assert await authority.original_email(conn, form, {"v1": first_key, "v2": second_key}, LIVE_NOW) == email
            if version == "v1":
                assert await authority.original_email(conn, form, {"v2": second_key}, LIVE_NOW) is None


def test_adr22_thresholds_and_single_bonus():
    base_payload = lead()
    base_payload["form"] = {"servicio_relacionado": "Cloud y DevOps", "mensaje": "m" * 30}
    request = LeadIntakeRequest.model_validate(base_payload)
    assert (compute_triage(request)["score"], compute_triage(request)["lead_tag"]) == (25, "Cold")
    value = snapshot()
    for touch in TOUCHES:
        value[touch]["gbraid"] = "TEST_BRAID_MATRIX"
    multiple = compute_triage(request, verified_click=scoreable_click(sanitize(value, LIVE_NOW)))
    assert (multiple["score"], multiple["lead_tag"], multiple["breakdown"]["click_id_present"]) == (35, "Qualified", 10)

    base_payload["form"]["mensaje"] = "m" * 250
    commercial = compute_triage(LeadIntakeRequest.model_validate(base_payload))
    assert commercial["score"] == 45 and commercial["lead_tag"] == "Qualified"
    assert "click_id_present" not in commercial["breakdown"]

    for touch in TOUCHES:
        value[touch]["msclkid"] = "TEST_CONFLICT"
    assert not scoreable_click(sanitize(value, LIVE_NOW))


@pytest.mark.asyncio
@pytest.mark.parametrize("provider,field,synthetic_id", [
    ("google", "gclid", "UnmarkedLabClick"),
    ("microsoft", "msclkid", "abcde0123456789fabcde0123456789f"),
])
async def test_production_snapshot_provenance_and_withdrawal(pool, monkeypatch, provider, field, synthetic_id):
    monkeypatch.setenv("CRM_ATTRIBUTION_PROFILE", "production")
    monkeypatch.setenv("CRM_ATTRIBUTION_SCOPE", authority.PRODUCTION_SCOPE)
    now = datetime.now(timezone.utc)
    form = lead(f"l4-{uuid4().hex}@example.test")
    async with pool.acquire() as conn:
        key = uuid4()
        cap = await authority.issue_attempt(conn, key, authority.PRODUCTION_SCOPE, now)
        value = snapshot(now, provider=provider, field=field)
        for k in THREE:
            value[k][field] = synthetic_id
        value["consent"].update(policy_version="sistenovo-consent-v2", analytics_storage="denied",
                                ad_personalization="denied")
        value["consent"]["provider_permissions"] = {
            p: "granted" if p in ("google", "microsoft") else "unknown" for p in authority.PROVIDERS
        }
        assert not authority.snapshot_purposes({**value, "consent": {
            **value["consent"], "policy_version": "sistenovo-consent-v1",
        }}, now)
        issued = await claim(conn, key, cap, form, value)
        assert issued["selection"] == "ATTRIBUTED"
        result = await ingest(conn, key, {**form, "attribution": value}, issued["claim"])
        assert await conn.fetchval(
            """SELECT count(*) FROM webform_ads_evidence WHERE submission_id=$1
               AND authority='browser-snapshot:v1' AND state='SNAPSHOT_VALIDATED'""", key,
        ) == 3
        assert not await authority.withdraw_known(conn, key, authority.PRODUCTION_SCOPE, "a" * 43, now)
        assert await authority.withdraw_known(conn, key, authority.PRODUCTION_SCOPE, cap, now)
        assert await authority.withdraw_known(conn, key, authority.PRODUCTION_SCOPE, cap, now)
        assert await conn.fetchval("SELECT count(*) FROM webform_intake_receipts WHERE submission_id=$1", key) == 1
        assert not await authority.verified_evidence(conn, key, provider, "ads_attribution", now)
        assert await conn.fetchval("SELECT redacted_at IS NOT NULL FROM webform_attribution WHERE submission_id=$1", key)
        assert not await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM webform_original_identity WHERE formulario_id=$1)", UUID(result["formulario_id"]),
        )
        denied_key = uuid4()
        denied_cap = await authority.issue_attempt(conn, denied_key, authority.PRODUCTION_SCOPE, now)
        value["consent"]["ad_user_data"] = "denied"
        commercial = await claim(conn, denied_key, denied_cap, form, value)
        assert commercial["selection"] == "COMMERCIAL"
        await ingest(conn, denied_key, form, commercial["claim"])
        assert not await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM webform_attribution WHERE submission_id=$1)", denied_key,
        )
