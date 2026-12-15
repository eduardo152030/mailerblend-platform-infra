"""Import pinned inactive n8n workflows with environment-specific bindings."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import re
import tempfile
from urllib.parse import urlsplit

TARGET = "LssResearch416v1"
N8N = "lss-integrated-qa-n8n-1"
DATABASE = "lss-integrated-qa-n8n-postgres-1"
RESEARCH = "LSS — Commercial Discovery and Research"
REMINDERS = "EVA - Telegram Human Reminders"
ENRICHMENT = "2. Lead Enrichment & Conversation (QA)"
NAME = RESEARCH
FIELDS = ("name", "nodes", "connections", "settings", "active")


def query(sql):
    command = ["docker", "exec", "-i", DATABASE, "sh", "-c",
               'exec psql -XqAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"']
    if DATABASE == "infra-pulpo-postgres-1":
        command[-1] = command[-1].replace('"$POSTGRES_DB"', 'n8n')
    result = subprocess.run(command, input="BEGIN READ ONLY; " + sql + "; ROLLBACK;",
                            text=True, capture_output=True, check=True)
    return [json.loads(row) for row in result.stdout.splitlines()]


def current():
    rows = query(f"""SELECT row_to_json(w) FROM (
        SELECT id, name, nodes, connections, settings, active, "isArchived"
        FROM workflow_entity WHERE id = '{TARGET}'
        OR name = '{NAME}') w""")
    if not rows:
        return None
    if len(rows) != 1 or rows[0]["id"] != TARGET or rows[0]["name"] != NAME or rows[0]["isArchived"] or rows[0]["active"]:
        raise SystemExit("Unexpected identity, duplicate, archived or active target")
    return {key: rows[0][key] for key in FIELDS}


QA = {
    "ENVIRONMENT": "INTEGRATED_QA",
    "SOURCE": "SYNTHETIC",
    "DISCOVERY_URL": "http://mock-providers:8080/v1/discovery",
    "PLACES_URL": "http://signals-worker:3001/enrich/places",
    "PLACES_PROVIDER": "QA_PLACES_MOCK",
    "INFERENCE_URL": "http://mock-providers:8080/v1/research",
    "MODEL": "research-mock-v1",
    "ANALYSIS_MODE": "MOCK",
    "CRM_ORIGIN": "http://crm-api:8080",
}


QA_E4B = dict(QA, INFERENCE_URL="http://router:8090/v1/chat/completions",
              MODEL="gemma-4-e4b", ANALYSIS_MODE="LOCAL_INFERENCE")


def render(workflow, profile, packs):
    if set(profile) != set(QA):
        raise SystemExit("Incomplete provider profile")
    if profile not in (QA, QA_E4B):
        if (profile["ENVIRONMENT"] != "PRODUCTION" or profile["SOURCE"] == "SYNTHETIC"
                or profile["ANALYSIS_MODE"] != "LOCAL_INFERENCE"):
            raise SystemExit("Invalid commercial source")
        for key, value in profile.items():
            if key.endswith(("_URL", "_ORIGIN")):
                try:
                    url = urlsplit(value)
                    port = url.port
                except ValueError:
                    raise SystemExit("Invalid provider URL") from None
                labels = (url.hostname or "").split(".")
                if port == 0 or url.netloc.endswith(":") or any(
                    not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in labels
                ):
                    raise SystemExit("Invalid provider host or port")
                if (url.scheme != "https" or not url.hostname or url.username or url.password
                        or url.fragment or url.query or not re.fullmatch(r"https://[a-zA-Z0-9./:_-]+", value)):
                    raise SystemExit("Provider requires an approved HTTPS endpoint")
                if key == "CRM_ORIGIN" and url.path:
                    raise SystemExit("CRM origin must not include a path")
            elif not re.fullmatch(r"[a-zA-Z0-9_.-]+", value) or "MOCK" in value.upper():
                raise SystemExit("Invalid production provider")
    selected = packs.split(",")
    if len(set(selected)) != len(selected) or not set(selected) <= {"GUARDIAN", "MOTOR", "FORTALEZA"}:
        raise SystemExit("Invalid pack selection")
    raw = json.dumps(workflow)
    for key, value in dict(profile, PACKS=packs).items():
        raw = raw.replace("__" + key + "__", value)
    result = json.loads(raw)
    if profile["ANALYSIS_MODE"] == "MOCK":
        inference = next(node for node in result["nodes"] if node["name"] == "Analyze Evidence with CT630")
        inference.pop("credentials")
        inference["parameters"].pop("authentication")
        inference["parameters"].pop("genericAuthType")
    return result


def bind(workflow):
    rows = query("""SELECT json_build_object('node', n->>'name', 'id', c.id, 'name', c.name)
        FROM workflow_entity w CROSS JOIN LATERAL jsonb_array_elements(w.nodes::jsonb) n
        JOIN credentials_entity c ON c.id=n#>>'{credentials,httpHeaderAuth,id}'
        WHERE w.id='LssCrmImportQa1' AND c.type='httpHeaderAuth'""")
    sources = {"Enrich with Places": "PLACES", "Analyze Evidence with CT630": "INFERENCE",
               "Send CRM Import": "CRM"}
    bindings = {sources[row["node"]]: {"id": row["id"], "name": row["name"]} for row in rows}
    if len(bindings) != 3 or len(rows) != 3:
        raise SystemExit("Incomplete QA credential mapping")
    for node in workflow["nodes"]:
        if "credentials" in node:
            key = node["credentials"]["httpHeaderAuth"]["id"]
            node["credentials"]["httpHeaderAuth"] = bindings[key.removeprefix("__").removesuffix("_ID__")]


def import_graph(workflow):
    payload = json.dumps([dict(workflow, id=TARGET)])
    command = ["docker", "exec", "-i", N8N, "sh", "-eu", "-c",
               """file=$(mktemp /tmp/research.XXXXXX)
trap 'rm -f "$file"' EXIT
cat > "$file"
n8n import:workflow --input="$file" """]
    result = subprocess.run(command, input=payload, text=True, capture_output=True)
    if result.returncode or current() != workflow:
        raise SystemExit("Import or readback failed")


def reconcile(workflow, backup_dir, apply):
    previous = current()
    if previous == workflow:
        return "UNCHANGED"
    action = "UPDATE" if previous else "CREATE"
    if not apply:
        return action + "_INACTIVE"
    if previous:
        backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=backup_dir, prefix=TARGET + "-",
                                         suffix=".json", delete=False) as backup:
            json.dump(previous, backup)
        print("BACKUP", backup.name, hashlib.sha256(Path(backup.name).read_bytes()).hexdigest(), flush=True)
    try:
        import_graph(workflow)
    except (Exception, SystemExit) as failure:
        if previous:
            try:
                observed = current()
            except (Exception, SystemExit):
                raise SystemExit(
                    f"Import failed. Unsafe target for automatic rollback. Inspect backup {backup.name}"
                ) from failure
            if observed != previous:
                import_graph(previous)
        raise
    return "UPDATED_INACTIVE" if previous else "CREATED_INACTIVE"


def bind_reminders(workflow, apply):
    credential = {"id": "LssReminder416QA", "name": "Isolated reminder inbox"}
    matches = query("""SELECT json_build_object('id',id,'name',name,'type',type)
        FROM credentials_entity WHERE id='LssReminder416QA' OR name='Isolated reminder inbox'""")
    if matches and matches != [dict(credential, type="telegramApi")]:
        raise SystemExit("Unexpected reminder credential")
    if not matches and apply:
        data = {"baseUrl": "http://mock-providers:8080", "accessToken": "isolated416"}
        payload = [dict(credential, type="telegramApi", data=data)]
        subprocess.run(["docker", "exec", "-i", N8N, "sh", "-eu", "-c",
                        """file=$(mktemp /tmp/reminder.XXXXXX)
trap 'rm -f "$file"' EXIT
cat > "$file"
n8n import:credentials --input="$file" """],
                       input=json.dumps(payload), text=True, capture_output=True, check=True)
    for node in workflow["nodes"]:
        if node["type"] == "n8n-nodes-base.telegramTrigger":
            node.update(type="n8n-nodes-base.manualTrigger", parameters={})
            node.pop("credentials")
        elif node["type"] == "n8n-nodes-base.telegram":
            node["credentials"]["telegramApi"] = credential
    fixture = {
        "id": "c88fa3e2-7244-492c-ac8e-81c1052ef2ba", "name": "Test message",
        "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [-200, 300],
        "parameters": {"jsCode": """return [{json: {message: {
  chat: {id: 416}, text: 'eva, recuérdame en 1 minuto revisar el informe'
}}}];"""},
    }
    workflow["nodes"].append(fixture)
    links = workflow["connections"]
    links["Test message"] = links["Telegram Trigger"]
    links["Telegram Trigger"] = {"main": [[{"node": "Test message", "type": "main", "index": 0}]]}


def main():
    global N8N, DATABASE, TARGET, NAME
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rollback", action="store_true", help="Read a pinned private snapshot from stdin")
    parser.add_argument("--qa-e4b", action="store_true")
    parser.add_argument("--lead-enrichment", action="store_true")
    parser.add_argument("--packs", default="GUARDIAN,MOTOR,FORTALEZA")
    parser.add_argument("--production-profile", type=Path)
    parser.add_argument("--approve-production-sha256")
    args = parser.parse_args()
    raw = sys.stdin.buffer.read()
    if hashlib.sha256(raw).hexdigest() != args.sha256:
        raise SystemExit("Artifact digest mismatch")
    workflow = json.loads(raw)
    if workflow.get("name") == REMINDERS:
        NAME = REMINDERS
        TARGET = "LssReminder416v1"
    elif workflow.get("name") == ENRICHMENT:
        if not args.lead_enrichment:
            raise SystemExit("--lead-enrichment required")
        NAME = ENRICHMENT
        TARGET = "LssLeadEnrich416v1"
    if (workflow["name"] != NAME or workflow["active"] is not False
            or set(workflow) != set(FIELDS)):
        raise SystemExit("Unexpected Research release")
    profile = QA_E4B if args.qa_e4b else QA
    lock_path = "/tmp/lss-qa-heavy.lock"
    backup_dir = Path("/opt/lss-qa/backups")
    if args.production_profile:
        if args.qa_e4b:
            raise SystemExit("QA profile cannot target production")
        if NAME == REMINDERS:
            TARGET = "I5ZFvl8PWNBxQorw"
        config = json.loads(args.production_profile.read_text())
        profile = config["providers"]
        if profile.get("ENVIRONMENT") != "PRODUCTION" or args.approve_production_sha256 != args.sha256:
            raise SystemExit("Explicit production digest required")
        N8N = "infra-pulpo-n8n-1"
        DATABASE = "infra-pulpo-postgres-1"
        lock_path = "/tmp/lss-production-workflow.lock"
        backup_dir = Path("/opt/infra-pulpo/backups")
    with open(lock_path, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.rollback:
            if current() is None:
                raise SystemExit("Rollback requires an existing inactive target")
            if args.production_profile and "mock-providers:" in json.dumps(workflow):
                raise SystemExit("QA snapshot cannot be restored in production")
        else:
            if NAME == RESEARCH:
                workflow = render(workflow, profile, args.packs)
            if args.production_profile:
                bindings = config["credentials"]
                kind = "telegramApi" if NAME == REMINDERS else "httpHeaderAuth"
                available = query(f"""SELECT json_build_object('id',id,'name',name)
                    FROM credentials_entity WHERE type='{kind}'""")
                for node in workflow["nodes"]:
                    if "credentials" in node:
                        key = node["credentials"][kind]["id"]
                        credential = bindings[key]
                        if credential not in available:
                            raise SystemExit("Missing environment credential")
                        node["credentials"][kind] = credential
            elif NAME == REMINDERS:
                bind_reminders(workflow, args.apply)
            else:
                bind(workflow)
        outcome = reconcile(workflow, backup_dir, args.apply)
        print(outcome, TARGET, args.sha256)


if __name__ == "__main__":
    main()
