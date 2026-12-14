"""Run on CT637 with the reviewed JSON on stdin and the #419 module on PYTHONPATH."""
import fcntl
import hashlib
import json
from pathlib import Path
import socket
import sys
import tempfile

import apply_research_workflow as qa


def deploy(workflow, apply):
    if socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("CT637 only")
    qa.TARGET = "Lss3Packs416v1"
    qa.NAME = "1. LinkedIn Search & Invite - 3 PACKS"
    if (workflow["name"] != qa.NAME or workflow["active"] is not False
            or set(workflow) != set(qa.FIELDS) or len(workflow["nodes"]) != 42):
        raise SystemExit("Unexpected replica")
    bindings = qa.query("""SELECT DISTINCT jsonb_build_object('id',c.id,'name',c.name)
        FROM workflow_entity w, jsonb_array_elements(w.nodes::jsonb) n
        JOIN credentials_entity c ON c.id=n#>>'{credentials,httpHeaderAuth,id}'
        WHERE w.id='LssResearch416v1' AND n->>'name'='Send CRM Import'
        AND c.type='httpHeaderAuth'""")
    if len(bindings) != 1:
        raise SystemExit("QA service binding unavailable")
    for node in workflow["nodes"]:
        if node["type"] == "n8n-nodes-base.httpRequest":
            url = node["parameters"]["url"]
            if node.get("disabled") and not url:
                continue
            if not url.lstrip("=").startswith("http://crm-api:8080/v1/linkedin-sourcing/"):
                raise SystemExit("Not a QA CRM endpoint")
            node["credentials"] = {"httpHeaderAuth": bindings[0]}
    backup_dir = Path("/opt/lss-qa/backups")
    with open("/tmp/lss-qa-heavy.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        existing = qa.current()
        if existing is not None and existing != workflow:
            raise SystemExit("Refusing to overwrite an edited replica")
        if qa.query("SELECT 1 FROM execution_entity WHERE status IN ('new','running') LIMIT 1"):
            raise SystemExit("QA busy")
        sql = """SELECT row_to_json(w) FROM
            (SELECT id,name,nodes,connections,settings,active FROM workflow_entity
            WHERE id <> 'Lss3Packs416v1' ORDER BY id) w"""
        before = qa.query(sql)
        if apply and existing is None:
            with tempfile.NamedTemporaryFile(dir=backup_dir, prefix="before-3packs-",
                                             suffix=".json", mode="w", delete=False) as f:
                json.dump(before, f)
            if json.loads(Path(f.name).read_text()) != before:
                raise SystemExit("Backup verification failed")
            print("Snapshot verified", len(before), flush=True)
        print(qa.reconcile(workflow, backup_dir, apply), flush=True)
        if apply:
            if qa.current() != workflow or qa.query(sql) != before:
                raise SystemExit("Readback mismatch")
            if qa.query("""SELECT 1 FROM shared_workflow a JOIN shared_workflow b
                    ON a."projectId"=b."projectId" WHERE a."workflowId"='Lss3Packs416v1'
                    AND b."workflowId"='LssResearch416v1'
                    AND a.role=b.role AND a.role='workflow:owner'""") != [1]:
                raise SystemExit("Unexpected project")
            print("Verified same project and unchanged peers", qa.TARGET)


if __name__ == "__main__":
    raw = sys.stdin.read()
    if hashlib.sha256(raw.encode()).hexdigest() != "69555030437b2dd3c737c1272ad15a1e65194afd3949a38c01ad7c030c67b7fb":
        raise SystemExit("Unreviewed canvas")
    deploy(json.loads(raw), sys.argv[1:] == ["--apply"])
