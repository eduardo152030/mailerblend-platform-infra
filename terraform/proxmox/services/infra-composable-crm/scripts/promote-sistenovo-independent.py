"""Deploy one reviewed CRM API or notification-worker release in CT618."""
import json
import os
from pathlib import Path
import re
import runpy
import socket
import subprocess as sp
import sys
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen


def main():
    os.umask(0o077)
    stage = Path(__file__).resolve().parent
    mode, release, revision = sys.argv[1:]
    if (socket.gethostname() != "infra-composable-crm"
        or not re.fullmatch(r"[a-f0-9]{40}", revision)
        or release not in {"19", "20"}
        or stage != Path("/opt/sistenovo-independent") / revision):
        raise SystemExit("Unexpected deployment scope")
    h = runpy.run_path(str(stage / "promote-sistenovo-crm.py"))
    inspect, env, check = (h[name] for name in ("inspect", "environment", "check"))
    api = release == "19"
    container = h["API"] if api else "crm-notifications-crm-notifications-1"
    current = inspect(container)
    labels = current["Config"]["Labels"]
    work = Path(labels["com.docker.compose.project.working_dir"])
    paths = [Path(p) for p in labels["com.docker.compose.project.config_files"].split(",")]
    project = "d051-crm-api" if api else "crm-notifications"
    service = "crm-api" if api else "crm-notifications"
    if labels["com.docker.compose.project"] != project or labels["com.docker.compose.service"] != service:
        raise RuntimeError("Unexpected running service")
    if api and paths != [h["API_CONFIG"]]:
        raise RuntimeError("Unexpected API Compose")
    if not api and (len(paths) != 2 or any(p.parent != work for p in paths)):
        raise RuntimeError("Unexpected worker Compose")
    settings = paths[0] if api else work / ".env"
    affected = list(dict.fromkeys([settings, *paths]))
    image = f"infra-composable-crm/{service}:{revision}"
    recipient = "CRM_TASK_REMINDER_RECIPIENT"
    if not api and env(current).get(recipient, "").strip():
        raise RuntimeError("Reminders must stay disabled")
    dsn = urlsplit(env(current)["CRM_DB_DSN"])
    role = unquote(dsn.username)
    if dsn.path != "/postgres" or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", role):
        raise RuntimeError("Unexpected database role")
    db = h["DB"]
    pg = ["docker", "run", "--rm", "-i", "--network", f"container:{db}", inspect(db)["Image"]]
    connection = ["-w", "-h", "127.0.0.1", "-U", "postgres", "-d", "postgres"]

    def sql(statement):
        return sp.check_output(pg + ["psql", "-XqAt", "-v", "ON_ERROR_STOP=1"] + connection,
                               input=statement, text=True).strip()

    def asserted_health():
        check("http://192.168.1.118:18088/ready", '"db":"ok"')
        with urlopen(h["ORIGIN"] + "/version.json", timeout=10) as response:
            version = json.load(response)["revision"]
            if "no-store" not in response.headers.get("Cache-Control", ""):
                raise RuntimeError("UI version cache policy changed")
        runpy.run_path(str(stage / "verify-sistenovo-ui.py"))["verify"](
            version, "http://192.168.1.118:18089", h["ORIGIN"]
        )
        return version

    def state():
        return {
            "image": inspect(container)["Image"],
            "files": [h["sha256"](p) for p in affected],
            "ui_version": asserted_health(),
            "worker": inspect("crm-notifications-crm-notifications-1")["Image"] if api else None,
            "api": inspect(h["API"])["Image"] if not api else None,
        }

    def compose(action):
        command = ["docker", "compose", "--project-directory", str(work), "-p", project,
                   "--env-file", "/dev/null" if api else str(settings)]
        for p in paths:
            command += ["-f", str(p)]
        if action == "config":
            return json.loads(sp.check_output(command + ["config", "--format", "json"], text=True))
        sp.run(command + ["up", "-d", "--no-build", "--no-deps", "--wait", "--wait-timeout", "75", service],
               check=True)

    def replace(data):
        tmp = settings.with_name(".sistenovo-r18-" + revision)
        with tmp.open("xb") as file:
            file.write(data)
        tmp.replace(settings)

    metadata = stage / "before.json"
    backup = stage / "postgres-before.dump"
    migration_path = stage / ("19_opportunity_attribution.sql" if api else "20_task_reminders.sql")
    sentinel = ("EXISTS(SELECT FROM information_schema.columns WHERE table_schema='public' "
                "AND table_name='oportunidades' AND column_name='conversion_attribution')" if api
                else "to_regclass('crm_notifications.task_reminder_delivery') IS NOT NULL")
    catalog = f"""SELECT current_database(), {sentinel}, NOT rolsuper,
        has_table_privilege(rolname,'public.{"oportunidades" if api else "pendientes"}','SELECT'),
        to_regclass('public.webform_qualification') IS NOT NULL
        FROM pg_roles WHERE rolname='{role}';"""
    if mode == "prepare":
        if metadata.exists():
            raise RuntimeError("Existing release backup")
        if sql("BEGIN READ ONLY;" + catalog + "ROLLBACK;") != "postgres|f|t|t|t":
            raise RuntimeError("Unexpected schema, migration or privileges")
        before = state()
        config = compose("config")["services"][service]
        if config["image"] != current["Config"]["Image"]:
            raise RuntimeError("Declared image differs from running image")
        if not api and (config.get("environment", {}).get(recipient) or "").strip():
            raise RuntimeError("Compose config enables reminders")
        (stage / "before.config").write_bytes(settings.read_bytes())
        with backup.open("xb") as stream:
            sp.run(pg + ["pg_dump", "--format=custom"] + connection, stdout=stream, check=True)
        with backup.open("rb") as stream:
            toc = sp.check_output(pg + ["pg_restore", "--list"], stdin=stream, text=True)
        for table in ("oportunidades", "pendientes", "webform_qualification", "conversiones_offline"):
            if f"TABLE DATA public {table} " not in toc:
                raise RuntimeError("Incomplete backup")
        before["backup_sha256"] = h["sha256"](backup)
        before["migration_sha256"] = h["sha256"](migration_path)
        with (stage / "build.log").open("xb") as log:
            sp.run(["docker", "build", "--tag", image, str(stage / "api")],
                   stdout=log, stderr=sp.STDOUT, check=True)
        before["candidate_image"] = inspect(image)["Id"]
        h["write_json"](metadata, before)
        print("PASS backup SHA and TOC, rollback configuration, exact source image, UI and privilege preflight", flush=True)
        return
    if mode != "promote":
        raise RuntimeError("Expected prepare or promote")
    before = json.loads(metadata.read_text())
    if (state() != {k: before[k] for k in ("image", "files", "ui_version", "worker", "api")}
        or h["sha256"](backup) != before["backup_sha256"]
        or h["sha256"](migration_path) != before["migration_sha256"]
        or inspect(image)["Id"] != before["candidate_image"]
        or sql("BEGIN READ ONLY;" + catalog + "ROLLBACK;") != "postgres|f|t|t|t"):
        raise RuntimeError("Preflight state changed")
    old_bytes = (stage / "before.config").read_bytes()
    declared = compose("config")["services"][service]
    expected_env = declared.get("environment", {})
    if any(env(current).get(k) != ("" if v is None else str(v)) for k, v in expected_env.items()):
        raise RuntimeError("Runtime and Compose environment differ")
    if api:
        config = json.loads(old_bytes)
        config["services"][service]["image"] = image
        candidate = json.dumps(config).encode()
        acl = ""
        predicate = f"""has_column_privilege('{role}', 'public.oportunidades', 'conversion_attribution', 'SELECT')
              AND has_column_privilege('{role}', 'public.oportunidades', 'conversion_attribution', 'INSERT')
              AND has_table_privilege('{role}', 'public.conversiones_offline', 'INSERT')"""
    else:
        candidate, count = re.subn(rb"(?m)^CRM_API_IMAGE=[^\r\n]*", f"CRM_API_IMAGE={image}".encode(), old_bytes)
        if count != 1:
            raise RuntimeError("Cannot identify worker image in private environment")
        table = "crm_notifications.task_reminder_delivery"
        acl = f'REVOKE ALL ON {table} FROM PUBLIC, "{role}"; GRANT SELECT, INSERT, UPDATE ON {table} TO "{role}";'
        predicate = " AND ".join([f"has_table_privilege('{role}', '{table}', '{verb}')"
                                  for verb in ("SELECT", "INSERT", "UPDATE")])
        predicate += f" AND NOT has_table_privilege('{role}', '{table}', 'DELETE')"
    migration = migration_path.read_text().rstrip()
    if not migration.endswith("COMMIT;"):
        raise RuntimeError("Migration is missing a transaction boundary")
    sql(migration.removesuffix("COMMIT;") + acl + f"""
        DO $$ BEGIN IF NOT ({predicate}) THEN
          RAISE EXCEPTION 'Unexpected release privileges';
        END IF; END $$;
        COMMIT;""")
    print(f"PASS migration {release} and scoped permissions", flush=True)
    try:
        replace(candidate)
        planned = compose("config")["services"][service]
        if planned != {**declared, "image": image} or (not api and (planned.get("environment", {}).get(recipient) or "").strip()):
            raise RuntimeError("Unsafe Compose output")
        compose("up")
        final = inspect(container)
        if (final["Image"] != before["candidate_image"] or
            any(env(final).get(k) != ("" if v is None else str(v)) for k, v in expected_env.items()) or
            final["State"]["Status"] != "running"):
            raise RuntimeError("Unexpected image or environment change")
        if not api and env(final).get(recipient, "").strip():
            raise RuntimeError("Reminders enabled unexpectedly")
        now = state()
        if any(now[k] != before[k] for k in ("ui_version", "worker", "api")):
            raise RuntimeError("Unrelated service changed")
    except BaseException:
        replace(old_bytes)
        compose("up")
        asserted_health()
        raise
    print(f"PASS {service} active: {final['Image']}; UI and unrelated service preserved", flush=True)


if __name__ == "__main__":
    main()
