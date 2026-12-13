"""Apply the pinned Research candidate on CT637 under the shared QA lock."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys

TARGET = "LssResearch416v1"
N8N = "lss-integrated-qa-n8n-1"
DATABASE = "lss-integrated-qa-n8n-postgres-1"
FIELDS = ("name", "nodes", "connections", "settings", "active")


def query(sql):
    command = ["docker", "exec", "-i", DATABASE, "sh", "-c",
               'exec psql -XqAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"']
    result = subprocess.run(command, input="BEGIN READ ONLY; " + sql + "; ROLLBACK;",
                            text=True, capture_output=True, check=True)
    return [json.loads(row) for row in result.stdout.splitlines()]


def current():
    rows = query("""SELECT row_to_json(w) FROM (
        SELECT id, name, nodes, connections, settings, active, "isArchived"
        FROM workflow_entity WHERE id = 'LssResearch416v1'
        OR name = 'LSS — Commercial Discovery and Research') w""")
    if not rows:
        return None
    if len(rows) != 1 or rows[0]["id"] != TARGET or rows[0]["isArchived"] or rows[0]["active"]:
        raise SystemExit("Unexpected identity, duplicate, archived or active target")
    return {key: rows[0][key] for key in FIELDS}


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    raw = sys.stdin.buffer.read()
    if hashlib.sha256(raw).hexdigest() != args.sha256:
        raise SystemExit("Artifact digest mismatch")
    workflow = json.loads(raw)
    if (workflow["name"] != "LSS — Commercial Discovery and Research" or workflow["active"] is not False
            or set(workflow) != set(FIELDS) or len(workflow["nodes"]) != 14):
        raise SystemExit("Unexpected Research release")
    with open("/tmp/lss-qa-heavy.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bind(workflow)
        previous = current()
        if previous == workflow:
            print("UNCHANGED", TARGET, args.sha256)
            return
        if previous is not None:
            raise SystemExit("Existing graph differs. Preserve it for review.")
        if not args.apply:
            print("CREATE_INACTIVE", TARGET, args.sha256)
            return
        payload = json.dumps([dict(workflow, id=TARGET)])
        command = ["docker", "exec", "-i", N8N, "sh", "-eu", "-c",
                   """file=$(mktemp /tmp/research.XXXXXXXX.json)
trap 'rm -f "$file"' EXIT
cat > "$file"
n8n import:workflow --input="$file" """]
        result = subprocess.run(command, input=payload, text=True, capture_output=True)
        if result.returncode or current() != workflow:
            raise SystemExit("Import or readback failed. Inspect target before retry.")
        print("CREATED_INACTIVE", TARGET, args.sha256)


if __name__ == "__main__":
    main()
