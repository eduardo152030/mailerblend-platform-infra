"""Provision protected Phase 4a credentials and synthetic actions on CT637."""
import base64
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import socket
import subprocess


def verifier(password):
    salt = secrets.token_bytes(16)
    salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 4096)
    client = hmac.digest(salted, b"Client Key", "sha256")
    stored = hashlib.sha256(client).digest()
    server = hmac.digest(salted, b"Server Key", "sha256")
    def encoded(value):
        return base64.b64encode(value).decode()
    return f"SCRAM-SHA-256$4096:{encoded(salt)}${encoded(stored)}:{encoded(server)}"


def main():
    if socket.gethostname() != "infra-sistenovo-qa" or Path.cwd() != Path("/opt/sistenovo-qa"):
        raise SystemExit("Run only in CT637 QA runtime")
    target = Path("phase4a.env")
    if target.exists():
        raise SystemExit("Existing protected state")
    password = secrets.token_hex(32)
    key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    data = (
        "QA_OFFLINE_MANUAL_DSN=postgresql://crm_qa_offline_login:" + password
        + "@postgres:5432/sistenovo_qa\nQA_OFFLINE_ARTIFACT_KEY=" + key + "\n"
    )
    fd = os.open(target, os.O_CREAT | os.O_WRONLY | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    commands = f"""
    BEGIN;
    SET LOCAL log_statement = 'none';
    SET LOCAL log_min_error_statement = 'panic';
    DO $check$ BEGIN
        IF current_database() <> 'sistenovo_qa' OR current_user <> 'postgres'
           OR EXISTS (SELECT 1 FROM pg_roles WHERE rolname='crm_qa_offline_login') THEN
            RAISE EXCEPTION 'Unexpected QA state';
        END IF;
    END $check$;
    CREATE ROLE crm_qa_offline_login LOGIN PASSWORD '{verifier(password)}';
    GRANT crm_offline_export TO crm_qa_offline_login;
    INSERT INTO offline_manual_actions VALUES
        ('sistenovo','google','Lead_Qualified','QA Google Qualified',30,30,true),
        ('sistenovo','google','Lead_Won','QA Google Won',30,30,false),
        ('sistenovo','microsoft','Lead_Qualified','QA Microsoft Qualified',30,30,true),
        ('sistenovo','microsoft','Lead_Won','QA Microsoft Won',30,30,false);
    COMMIT;
    """
    result = subprocess.run(
        ["docker", "exec", "-i", "sistenovo-crm-qa-postgres-1", "psql", "-Xq",
         "-U", "postgres", "-d", "sistenovo_qa", "-v", "ON_ERROR_STOP=1"],
        input=commands, capture_output=True, text=True,
    )
    if result.returncode:
        # Keep the protected state for reconciliation of an ambiguous commit.
        raise SystemExit("Offline QA provisioning failed; reconcile protected state")
    print("CT637 offline login and four synthetic actions provisioned")


if __name__ == "__main__":
    main()
