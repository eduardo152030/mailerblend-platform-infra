"""Phase 4a integration exercise against a new socket-only PostgreSQL database."""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.error import HTTPError
from urllib.request import Request
from uuid import UUID, uuid4

from cryptography.fernet import Fernet
import jwt

import qa_pitr as lab


def call(port, token, method, path, body=None, expected=200):
    req = Request(
        f"http://127.0.0.1:{port}/v1/conversiones-offline/manual/{path}",
        json.dumps(body).encode() if body is not None else None,
        {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method=method,
    )
    try:
        response = lab.HTTP.open(req, timeout=12)
    except HTTPError as error:
        response = error
    with response:
        data = response.read()
        if response.status != expected:
            raise AssertionError((method, path, response.status, expected))
        return json.loads(data) if response.headers.get_content_type() == "application/json" else data


async def exercise(args, temp):
    from app.attribution.authority import record_evidence, suppress
    from app.attribution.offline_csv import google_email, serialize
    from app.routers.v1.offline_manual import purge_expired

    cluster = lab.Cluster(temp, "offline", lab.free_port())
    shutil.copyfile(args.lambda_bundle, temp / "lead-handler.mjs")
    try:
        lab.initialize(cluster)
        schemas = lab.CRM / "database-schemas"
        lab.require([lab.PG / "psql", *cluster.params(), "-d", lab.DB, "-v", "ON_ERROR_STOP=1",
                     "-f", schemas / "23_offline_conversions_phase4a.sql"])
        cluster.psql("""
            CREATE ROLE synthetic_export LOGIN;
            GRANT crm_offline_export TO synthetic_export;
            CREATE ROLE synthetic_ordinary LOGIN;
            INSERT INTO offline_manual_actions VALUES
            ('sistenovo','google','Lead_Qualified','QA Google Qualified',30,30,true),
            ('sistenovo','google','Lead_Won','QA Google Won',30,30,false),
            ('sistenovo','microsoft','Lead_Qualified','QA Microsoft Qualified',30,30,true)
        """)
        assert cluster.psql("SELECT has_table_privilege('synthetic_ordinary','offline_conversion_eligibility','SELECT')") == "f"
        key = "test-only-signing-key-with-at-least-thirty-two-bytes"
        issuer = "https://crm.example.test/auth/v1"

        def token(mode):
            return jwt.encode({
                "sub": str(uuid4()), "iss": issuer, "aud": "authenticated", "role": "authenticated",
                "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
                "app_metadata": {"project_roles": {"form_entries": mode}},
            }, key, algorithm="HS256")

        editor, viewer = token("editor"), token("viewer")
        dsn = f"postgresql://synthetic_export@/{lab.DB}?host={cluster.socket}&port={cluster.port}"
        config = {
            "CRM_AUTH_ENABLED": "1", "CRM_AUTH_JWT_SECRET": key, "CRM_AUTH_ISSUER": issuer,
            "CRM_OFFLINE_MANUAL_SYNTHETIC": "1", "CRM_OFFLINE_MANUAL_DSN": dsn,
            "CRM_OFFLINE_ARTIFACT_KEY": Fernet.generate_key().decode(),
        }
        with lab.ingress(temp, cluster, api_settings=config) as (gate, api):
            google, body = await lab.create(cluster, gate, "offline-google", paid=True)
            data = lab.commercial(cluster, google)
            assert data
            contact, form, deal = data[:3]
            google_id = cluster.psql(f"SELECT id FROM conversiones_offline WHERE oportunidad_id='{deal}' AND event_name='Lead_Qualified'")
            assert google_id, "Expected initial Qualified from real intake"
            assert cluster.psql(f"SELECT conversion_value IS NULL FROM conversiones_offline WHERE id='{google_id}'") == "t"

            def preview(provider, who=editor, expected=200):
                return call(api, who, "GET", f"preview?provider={provider}", expected=expected)

            preview("google", viewer, 403)
            assert next(r for r in preview("google")["items"] if r["id"] == google_id)["status"] == "pending"
            same_contact, _ = await lab.create(cluster, gate, "offline-google", paid=True)
            second = lab.commercial(cluster, same_contact)
            assert second[0] == contact and second[1] != form and second[2] != deal
            second_id = cluster.psql(f"SELECT id FROM conversiones_offline WHERE oportunidad_id='{second[2]}'")
            cluster.psql(f"""UPDATE webform_attribution SET snapshot=jsonb_set(snapshot,'{{paid_ambiguity_at}}',
                to_jsonb(statement_timestamp())) WHERE formulario_id='{second[1]}'""")
            assert next(r for r in preview("google")["items"] if r["id"] == second_id)["reason"] == "AMBIGUOUS_PLATFORM"
            cluster.psql(f"""UPDATE webform_attribution SET snapshot=jsonb_set(snapshot-'paid_ambiguity_at',
                '{{consent,ad_storage}}','"denied"') WHERE formulario_id='{second[1]}'""")
            assert next(r for r in preview("google")["items"] if r["id"] == second_id)["reason"] == "CONSENT_DENIED"
            assert next(r for r in preview("google")["items"] if r["id"] == google_id)["status"] == "pending"
            print("Two forms for one contact: origin-specific eligibility, ambiguity before fallback, denied consent")
            cluster.psql(f"UPDATE contactos SET email='edited-offline@example.test' WHERE id='{contact}'")
            cluster.psql(f"UPDATE oportunidades SET estado='Perdido' WHERE id='{deal}'")
            assert next(r for r in preview("google")["items"] if r["id"] == google_id)["reason"] == "INVALID_COMMERCIAL_EVENT"
            cluster.psql(f"UPDATE oportunidades SET estado='Ganado' WHERE id='{deal}'")
            won = cluster.psql(f"SELECT id FROM conversiones_offline WHERE oportunidad_id='{deal}' AND event_name='Lead_Won'")
            assert next(r for r in preview("google")["items"] if r["id"] == won)["reason"] == "MISSING_COMMITTED_NET_VALUE"
            quote = cluster.psql(f"""INSERT INTO presupuestos(contacto_id,oportunidad_id,quote_number,title,
                quote_value,currency,status,accepted_at) VALUES ('{contact}','{deal}','QA-OFFLINE','QA net committed',
                6000.00,'EUR','Accepted',now()) RETURNING id""").splitlines()[0]
            call(api, editor, "POST", f"confirmed-value/{won}",
                 {"quote_id": quote, "net_committed_without_tax": True})
            assert next(r for r in preview("google")["items"] if r["id"] == won)["conversion_value"] == "6000.00"
            cluster.psql(f"UPDATE oportunidades SET estado='Perdido' WHERE id='{deal}'; UPDATE oportunidades SET estado='Ganado' WHERE id='{deal}'")
            assert cluster.psql(f"SELECT count(*) FROM conversiones_offline WHERE oportunidad_id='{deal}'") == "2"

            microsoft = lab.post(gate, "reconciliation/bootstrap", {})
            at = datetime.now(timezone.utc)
            conn = await cluster.connect()
            try:
                assert await record_evidence(conn, UUID(microsoft["submission_id"]), "sistenovo-qa", "microsoft",
                    "ads_attribution", "VERIFIED", "sistenovo-consent-v1", "TEST_REFERENCE", "synthetic",
                    at, at+timedelta(hours=1))
            finally:
                await conn.close()
            touch = body["attribution"]["last_paid_touch"]
            touch.pop("gclid")
            touch.update(provider="microsoft", msclkid="0000000000000000000000000000004a")
            body["attribution"]["consent"].update(microsoft_ad_storage="granted", ad_storage="unknown", ad_user_data="unknown")
            body["attribution"]["consent"]["provider_permissions"].update(google="unknown", microsoft="granted")
            body["Email"] = "offline-microsoft@example.test"
            lab.post(gate, "submit", body, microsoft)
            ms_deal = lab.commercial(cluster, microsoft)[2]
            ms_id = cluster.psql(f"SELECT id FROM conversiones_offline WHERE oportunidad_id='{ms_deal}'")

            data = {"provider": "google", "ids": [google_id, won]}
            def concurrent(_):
                try:
                    return call(api, editor, "POST", "batches", data, 201)
                except AssertionError as error:
                    assert error.args[0][-2] == 409
                    return None

            with ThreadPoolExecutor(2) as pool:
                results = list(pool.map(concurrent, range(2)))
            issued, = [result for result in results if result]
            google_path = f"batches/{issued['id']}/download"
            google_csv = call(api, editor, "GET", google_path)
            assert call(api, editor, "GET", google_path) == google_csv
            assert hashlib.sha256(google_csv).hexdigest() == issued["checksum"]
            assert google_email("offline-google@example.test").encode() in google_csv
            assert b"edited-offline" not in google_csv and b"6000.00,EUR" in google_csv
            other = call(api, editor, "POST", "batches", {"provider":"microsoft","ids":[ms_id]}, 201)
            ms_path = f"batches/{other['id']}/download"
            microsoft_csv = call(api, editor, "GET", ms_path)
            assert b"Microsoft Click ID" in microsoft_csv and microsoft_csv.endswith(b",,\r\n")
            if args.ui_dist:
                subprocess.run(
                    ["node", str(Path(__file__).with_name("qa_offline_browser.mjs")), str(args.ui_dist)],
                    input=json.dumps({"api": f"http://127.0.0.1:{api}", "token": editor,
                                      "batch": issued["id"], "checksum": issued["checksum"]}),
                    env=lab.SAFE_ENV | {name: os.environ[name] for name in ("QA_PLAYWRIGHT_MODULE", "QA_CHROMIUM")},
                    text=True, check=True, timeout=60,
                )
            conn = await cluster.connect()
            try:
                await suppress(conn, UUID(google["submission_id"]), datetime.now(timezone.utc))
            finally:
                await conn.close()
            call(api, editor, "GET", google_path, expected=410)
            cluster.psql(f"UPDATE offline_manual_batches SET expires_at=now()-interval '1 second' WHERE id='{other['id']}'")
            call(api, editor, "GET", ms_path, expected=410)
            assert cluster.psql("SELECT count(*) FROM offline_manual_batches WHERE ciphertext IS NULL AND delivered_at IS NOT NULL") == "2"
            call(api, editor, "POST", f"batches/{other['id']}/recover", expected=409)
            vectors = {
                " A.B@Gmail.com ": "ab@gmail.com",
                " A.B+Tag@GoogleMail.com ": "ab+tag@googlemail.com",
                " A.B+Tag@Gmail.com ": "ab+tag@gmail.com",
                " A.B+Tag@Example.Test ": "a.b+tag@example.test",
            }
            for original, normalized in vectors.items():
                assert google_email(original) == hashlib.sha256(normalized.encode()).hexdigest()
            try:
                google_email("a b@example.test")
            except ValueError:
                pass
            else:
                raise AssertionError("Internal whitespace accepted")
            sample = {"id": uuid4(), "destination_name": "QA Google", "conversion_value": Decimal("12.34"),
                      "currency": "EUR", "conversion_time": datetime.now(timezone.utc),
                      "original_email": "safe@example.test", "gclid": "UnmarkedFixtureClick"}
            assert b"UnmarkedFixtureClick" not in serialize("google", [sample])
            assert b"TEST_PITR" in google_csv
            try:
                serialize("google", [{"destination_name": "=2+2"}])
            except ValueError:
                pass
            else:
                raise AssertionError("Spreadsheet formula accepted")
            withdrawn, _ = await lab.create(cluster, gate, "offline-withdrawn", paid=True)
            withdrawn_deal = lab.commercial(cluster, withdrawn)[2]
            withdrawn_id = cluster.psql(f"SELECT id FROM conversiones_offline WHERE oportunidad_id='{withdrawn_deal}'")
            assert next(r for r in preview("google")["items"] if r["id"] == withdrawn_id)["status"] == "pending"
            conn = await cluster.connect()
            try:
                await suppress(conn, UUID(withdrawn["submission_id"]), datetime.now(timezone.utc))
            finally:
                await conn.close()
            call(api, editor, "POST", "batches", {"provider":"google","ids":[withdrawn_id]}, 409)
            cluster.psql(f"""INSERT INTO conversiones_offline(oportunidad_id,platform,event_name,
                conversion_value,currency,click_id,conversion_time)
                VALUES ('{deal}','GOOGLE','Lead_Qualified',300.00,'EUR','TEST_LEGACY',now())""")
            assert cluster.psql("SELECT reason || ':' || conversion_value FROM offline_conversion_eligibility WHERE project IS NULL") == "LEGACY:300.00"
            delayed = cluster.psql(f"""INSERT INTO oportunidades(contacto_id,formulario_id,deal_name,lead_tag)
                VALUES ('{contact}','{form}','QA transition','Cold') RETURNING id""").splitlines()[0]
            assert cluster.psql(f"SELECT count(*) FROM conversiones_offline WHERE oportunidad_id='{delayed}'") == "0"

            def transition(_):
                cluster.psql(f"UPDATE oportunidades SET lead_tag='Qualified' WHERE id='{delayed}'")

            with ThreadPoolExecutor(2) as pool:
                list(pool.map(transition, range(2)))
            assert cluster.psql(f"SELECT count(*) FROM conversiones_offline WHERE oportunidad_id='{delayed}'") == "1"
            print("Retirement after preview blocked claim; simultaneous Qualified transitions produced one event; legacy 300.00 preserved")
            recovery, _ = await lab.create(cluster, gate, "offline-recovery", paid=True)
            rec_contact, _, rec_deal = lab.commercial(cluster, recovery)[:3]
            rec_id = cluster.psql(f"SELECT id FROM conversiones_offline WHERE oportunidad_id='{rec_deal}'")
            rec_data = {"provider": "google", "ids": [rec_id]}
            expired = call(api, editor, "POST", "batches", rec_data, 201)
            expired_id = expired["id"]
            locking = await cluster.connect()
            sweeper = await cluster.connect()
            try:
                await locking.execute(
                    "UPDATE offline_manual_batches SET expires_at=clock_timestamp()-interval '1 second' WHERE id=$1",
                    UUID(expired_id),
                )
                async with locking.transaction():
                    assert await locking.fetchval(
                        "SELECT ciphertext IS NOT NULL FROM offline_manual_batches WHERE id=$1 FOR UPDATE",
                        UUID(expired_id),
                    )
                    assert await asyncio.wait_for(purge_expired(sweeper), timeout=1) == 0
            finally:
                await locking.close()
                await sweeper.close()
            lab.wait_until(lambda: cluster.psql(f"SELECT ciphertext IS NULL AND purged_at IS NOT NULL AND "
                                              f"delivered_at IS NULL FROM offline_manual_batches WHERE id='{expired_id}'") == "t",
                           seconds=36)
            assert call(api, editor, "GET", "batches")["items"][0]["delivery_state"] == "expired_undelivered"

            def recover_race(_):
                try:
                    return call(api, editor, "POST", f"batches/{expired_id}/recover")
                except AssertionError as error:
                    assert error.args[0][-2] == 409
                    return None

            with ThreadPoolExecutor(2) as pool:
                released, = [result for result in pool.map(recover_race, range(2)) if result]
            assert released["released"] == 1
            regenerated = call(api, editor, "POST", "batches", rec_data, 201)
            assert regenerated["id"] != expired_id and regenerated["checksum"] == expired["checksum"]
            assert cluster.psql(f"SELECT conversion_ids[1]='{rec_id}' AND released_at IS NOT NULL "
                                f"FROM offline_manual_batches WHERE id='{expired_id}'") == "t"
            conn = await cluster.connect()
            try:
                await suppress(conn, UUID(recovery["submission_id"]), datetime.now(timezone.utc))
            finally:
                await conn.close()
            call(api, editor, "GET", f"batches/{regenerated['id']}/download", expected=410)
            call(api, editor, "POST", f"batches/{regenerated['id']}/recover", expected=409)
            print("R01/R04: periodic purge without history; one concurrent release, same conversion and bytes on reissue; revoked download blocked")

            race, _ = await lab.create(cluster, gate, "offline-race", paid=True)
            race_contact, _, race_deal = lab.commercial(cluster, race)[:3]
            cluster.psql(f"UPDATE oportunidades SET estado='Ganado' WHERE id='{race_deal}'")
            race_won = cluster.psql(f"SELECT id FROM conversiones_offline WHERE oportunidad_id='{race_deal}' AND event_name='Lead_Won'")
            race_qualified = cluster.psql(f"SELECT id FROM conversiones_offline WHERE oportunidad_id='{race_deal}' AND event_name='Lead_Qualified'")
            race_quote = cluster.psql(f"""INSERT INTO presupuestos(contacto_id,oportunidad_id,quote_number,title,
                quote_value,currency,status,accepted_at) VALUES ('{race_contact}','{race_deal}','QA-RACE','QA net committed',
                120.45,'EUR','Accepted',now()) RETURNING id""").splitlines()[0]
            call(api, editor, "POST", f"confirmed-value/{race_won}",
                 {"quote_id": race_quote, "net_committed_without_tax": True})
            conn = await cluster.connect()
            try:
                for sql, row_id in (
                    (f"UPDATE presupuestos SET line_items='[{{}}]'::jsonb WHERE id='{race_quote}'", race_won),
                    (f"UPDATE oportunidades SET estado='Perdido' WHERE id='{race_deal}'", race_qualified),
                ):
                    async with conn.transaction():
                        await conn.execute(sql)
                        blocked = asyncio.create_task(asyncio.to_thread(
                            call, api, editor, "POST", "batches", {"provider": "google", "ids": [row_id]}, 409,
                        ))
                        await asyncio.sleep(.2)
                        assert not blocked.done()
                    await blocked
            finally:
                await conn.close()
            assert cluster.psql("SELECT count(*) FROM offline_manual_batches") == "4"
            print("R03: quote edit and cancellation committed ahead of concurrent claims; both exports rejected")
            args.output.mkdir(mode=0o700, exist_ok=True)
            for name, content in (("google-synthetic.csv", google_csv), ("microsoft-synthetic.csv", microsoft_csv)):
                with (args.output / name).open("wb") as file:
                    file.write(content)
            print("PostgreSQL 16 / gateway / API: initial Qualified, cancellation/reopening, Won Decimal, masked original, roles")
            print("Claims concurrent: one winner; 2 encrypted batches / 3 rows, replay identical, revocation and expiry block delivery")
        lab.require([lab.PG / "psql", *cluster.params(), "-d", lab.DB, "-v", "ON_ERROR_STOP=1",
                     "-f", schemas / "rollback/23_offline_conversions_phase4a.sql"])
        assert cluster.psql("SELECT count(*) FROM offline_manual_batches") == "4"
        print("Rollback preserves 4 batch audits")
    finally:
        cluster.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pg-bin", required=True, type=Path)
    parser.add_argument("--lambda-bundle", required=True, type=Path)
    parser.add_argument("--ui-dist", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    lab.PG = args.pg_bin
    with tempfile.TemporaryDirectory(prefix="crm-offline-4a-") as directory:
        asyncio.run(exercise(args, Path(directory)))
