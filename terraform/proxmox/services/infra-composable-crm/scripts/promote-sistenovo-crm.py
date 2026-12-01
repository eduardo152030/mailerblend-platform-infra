"""Promote only the CRM API and UI in CT618 after SQL and backup checks."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess as sp
import sys
import time
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen

API = "crm-api"
UI = "crm-ui-release-crm-ui-1"
DB = "supabase-db"
API_CONFIG = Path("/opt/healthcheck-d051/crm-api/compose.private.json")
UI_ROOT = Path("/opt/crm-ui-release")
UI_CONFIG = UI_ROOT / "docker-compose.yml"
ORIGIN = "https://infra-svc01.mailerblend.com"
BIND = "192.168.1.118"
SERVICE_PATH = Path("terraform/proxmox/services/infra-composable-crm")


def read(*cmd):
    return sp.check_output(cmd, text=True).strip()


def inspect(name):
    return json.loads(read("docker", "inspect", name))[0]


def environment(info):
    return dict(item.split("=", 1) for item in info["Config"]["Env"])


def check(url, expected=None):
    with urlopen(url, timeout=8) as response:
        data = response.read().decode()
    if expected and expected not in data:
        raise RuntimeError(f"Unexpected response from {url}")
    return data


def write_json(path, data):
    temporary = path.with_suffix(".tmp")
    with temporary.open("x") as handle:
        json.dump(data, handle)
    temporary.replace(path)


def compose(project, path, service, *, dotenv="/dev/null"):
    sp.run(["docker", "compose", "-p", project, "--env-file", str(dotenv), "-f", str(path),
            "up", "-d", "--no-build", "--no-deps", "--wait", "--wait-timeout", "75", service], check=True)


def validate_anon():
    html = check(ORIGIN)
    asset = re.search(r'<script[^>]+src="(/assets/[^"]+\.js)"', html)
    if not asset:
        raise RuntimeError("Cannot identify active UI asset")
    bundle = check(ORIGIN + asset[1])
    keys = set()
    for token in set(re.findall(r"eyJ[\w-]+\.eyJ[\w-]+\.[\w-]+", bundle)):
        try:
            segment = token.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
        except (ValueError, KeyError):
            continue
        if claims.get("role") == "anon" and claims.get("exp", 0) > time.time():
            keys.add(token)
    if len(keys) != 1:
        raise RuntimeError("Expected one current public anonymous UI key")
    return keys.pop()


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    os.umask(0o077)
    assert socket.gethostname() == "infra-composable-crm"
    stage = Path(__file__).resolve().parent
    assert stage.parent == Path("/opt/sistenovo-crm-release")
    action, sha = sys.argv[1:]
    assert re.fullmatch(r"[a-f0-9]{40}", sha) and stage.name == sha
    assert action in {"prepare", "promote", "prepare-commercial", "promote-commercial"}
    commercial = action.endswith("-commercial")
    action = action.removesuffix("-commercial")
    api_image = f"infra-composable-crm/crm-api:{sha}"
    ui_image = f"infra-composable-crm/crm-ui:{sha}"
    api = inspect(API)
    ui = inspect(UI)
    db = inspect(DB)
    source = stage / SERVICE_PATH
    pg = db["Image"]
    assert db["NetworkSettings"]["Ports"]["5432/tcp"] == [{"HostIp": BIND, "HostPort": "5432"}]
    dsn = urlsplit(environment(api)["CRM_DB_DSN"])
    db_name = dsn.path.strip("/")
    role = unquote(dsn.username)
    assert db_name == "postgres" and re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", role)
    pg_client = ["docker", "run", "--rm", "-i", "--network", f"container:{DB}", pg]
    pg_args = ["-w", "-h", "127.0.0.1", "-U", "postgres", "-d", db_name]
    psql = pg_client + ["psql", "-XqAt", "-v", "ON_ERROR_STOP=1"] + pg_args

    def sql(statement):
        return sp.check_output(psql, input=statement, text=True).strip()

    check(f"http://{BIND}:18088/ready", '"db":"ok"')
    check(f"http://{BIND}:18089/healthz")
    if commercial:
        assert sql(f"""SELECT to_regclass('public.webform_qualification') IS NOT NULL,
            to_regclass('public.latest_contact_qualification') IS NOT NULL,
            has_table_privilege('{role}', 'public.webform_qualification', 'SELECT'),
            has_table_privilege('{role}', 'public.webform_qualification', 'INSERT'),
            NOT has_table_privilege('{role}', 'public.webform_qualification', 'UPDATE'),
            NOT has_table_privilege('{role}', 'public.webform_qualification', 'DELETE');""") == "t|t|t|t|t|t"
        print("PASS: existing qualification schema and grants verified; no migration", flush=True)
    snapshot = stage / "before.json"
    if action == "prepare":
        assert not snapshot.exists()
        report = sql("""
        BEGIN READ ONLY;
        SELECT current_database(), current_setting('server_version_num'),
               to_regclass('public.webform_intake_receipts'),
               to_regclass('crm_notifications.form_delivery'),
               to_regclass('public.webform_qualification') IS NULL,
               to_regclass('public.latest_contact_qualification') IS NULL;
        ROLLBACK;""")
        fields = report.split("|")
        assert fields[0] == "postgres" and fields[1].startswith("16")
        assert fields[2:] == ["webform_intake_receipts", "crm_notifications.form_delivery"] + (["f", "f"] if commercial else ["t", "t"])
        role_ok = sql(f"""SELECT NOT rolsuper,
            has_table_privilege(rolname,'public.formulario_web','SELECT'),
            has_table_privilege(rolname,'public.webform_intake_receipts','INSERT')
            FROM pg_roles WHERE rolname='{role}';""")
        assert role_ok == "t|t|t"
        print("PASS: receipt, delivery and runtime role verified", flush=True)
        backup = stage / "postgres-before.dump"
        with backup.open("xb") as file:
            sp.run(pg_client + ["pg_dump", "--format=custom"] + pg_args, stdout=file, check=True)
        with backup.open("rb") as file:
            toc = sp.check_output(pg_client + ["pg_restore", "--list"], stdin=file, text=True)
        for table in ("contactos", "formulario_web", "oportunidades", "webform_intake_receipts"):
            assert f"TABLE DATA public {table} " in toc
        (stage / "postgres-before.sha256").write_text(sha256(backup))
        (stage / "api-before.json").write_bytes(API_CONFIG.read_bytes())
        assert UI_CONFIG.is_file() and (UI_ROOT / ".env").is_file()
        (stage / "ui-before.yml").write_bytes(UI_CONFIG.read_bytes())
        (stage / "ui-before.env").write_bytes((UI_ROOT / ".env").read_bytes())
        write_json(snapshot, {API: api["Image"], UI: ui["Image"]})
        key = validate_anon()
        env = dict(os.environ, VITE_CRM_AUTH_ANON_KEY=key)
        with (stage / "build.log").open("xb") as log:
            sp.run(["docker", "build", "--tag", api_image, str(source / "api")],
                   stdout=log, stderr=sp.STDOUT, check=True)
            sp.run(["docker", "build", "--tag", ui_image, "--build-arg", "VITE_CRM_AUTH_ANON_KEY", "--build-arg", f"CRM_UI_REVISION={sha}",
                    str(source / "compose/crm-ui")], stdout=log, stderr=sp.STDOUT, env=env, check=True)
        (stage / "ui-release.env").write_text(f"CRM_UI_IMAGE={ui_image}\n")
        write_json(stage / "built.json", {API: inspect(api_image)["Id"], UI: inspect(ui_image)["Id"]})
        print("PASS: checked backup, rollback inputs, API/UI images and existing public auth setting", flush=True)
        return

    before = json.loads(snapshot.read_text())
    built = json.loads((stage / "built.json").read_text())
    assert before == {API: api["Image"], UI: ui["Image"]}
    assert built == {API: inspect(api_image)["Id"], UI: inspect(ui_image)["Id"]}
    assert (stage / "api-before.json").read_bytes() == API_CONFIG.read_bytes()
    assert (stage / "ui-before.yml").read_bytes() == UI_CONFIG.read_bytes()
    assert (stage / "ui-before.env").read_bytes() == (UI_ROOT / ".env").read_bytes()
    backup_hash = sha256(stage / "postgres-before.dump")
    assert backup_hash == (stage / "postgres-before.sha256").read_text()
    if not commercial:
        migration = (source / "database-schemas/18_form_qualification.sql").read_text()
        assert migration.rstrip().endswith("COMMIT;")
        migration = migration.rstrip().removesuffix("COMMIT;") + f"""
        REVOKE ALL ON public.webform_qualification, public.latest_contact_qualification FROM PUBLIC, "{role}";
        GRANT SELECT, INSERT ON public.webform_qualification TO "{role}";
        DO $$
        BEGIN
          IF NOT has_table_privilege('{role}', 'public.webform_qualification', 'SELECT')
             OR NOT has_table_privilege('{role}', 'public.webform_qualification', 'INSERT')
             OR has_table_privilege('{role}', 'public.webform_qualification', 'UPDATE')
             OR has_table_privilege('{role}', 'public.webform_qualification', 'DELETE') THEN
            RAISE EXCEPTION 'Unexpected qualification privileges';
          END IF;
        END $$;
        COMMIT;"""
        sql(migration)
        print("PASS: migration 18 committed with SELECT and INSERT only", flush=True)
    config = json.loads((stage / "api-before.json").read_text())
    config["services"]["crm-api"]["image"] = api_image
    write_json(API_CONFIG, config)
    ui_started = False
    try:
        compose("d051-crm-api", API_CONFIG, "crm-api")
        check(f"http://{BIND}:18088/ready", '"db":"ok"')
        print("PASS: new CRMAPI healthy", flush=True)
        ui_started = True
        compose("crm-ui-release", UI_CONFIG, "crm-ui", dotenv=stage / "ui-release.env")
        check(f"http://{BIND}:18089/healthz")
        verifier = stage / "verify-sistenovo-ui.py"
        sp.run([sys.executable, str(verifier), sha, f"http://{BIND}:18089", ORIGIN], check=True)
        (UI_ROOT / ".env.new").write_bytes((stage / "ui-release.env").read_bytes())
        (UI_ROOT / ".env.new").replace(UI_ROOT / ".env")
        print("PASS: new UI healthy, public title updated", flush=True)
    except Exception:
        if ui_started:
            compose("crm-ui-release", UI_CONFIG, "crm-ui", dotenv=stage / "ui-before.env")
            (UI_ROOT / ".env.new").write_bytes((stage / "ui-before.env").read_bytes())
            (UI_ROOT / ".env.new").replace(UI_ROOT / ".env")
        write_json(API_CONFIG, json.loads((stage / "api-before.json").read_text()))
        compose("d051-crm-api", API_CONFIG, "crm-api")
        raise


if __name__ == "__main__":
    main()
