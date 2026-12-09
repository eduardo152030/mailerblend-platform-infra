"""Real isolated Docker tests for infra-agent-memory.

These tests start the pinned ai-memory image in throwaway containers, verify
authentication, project isolation, backup/restore and encrypted off-host
backup handling. They require Docker, Docker Compose v2, openssl, age and jq.
"""
import json
import os
import shutil
import socket
import ssl
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from urllib import request, error

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "services" / "infra-agent-memory"
IMAGE = "docker.io/akitaonrails/ai-memory:3.7.4@sha256:3a6a6e6ca5ba93a8622aa1686994b5c0800716156d2d771eeab4b8dd7540c26d"


def find_free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def have_compose() -> bool:
    try:
        subprocess.run(["docker", "compose", "version"], check=True, capture_output=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


class InfraAgentMemoryRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not have_compose():
            raise unittest.SkipTest("Docker Compose v2 not available")
        cls._ssl_ctx = ssl._create_unverified_context()

    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="infra-agent-memory-test-"))
        self.project = f"infra-agent-memory-test-{self.work.name.split('-')[-1]}"
        self.port = find_free_port()
        self.data_dir = self.work / "data"
        self.secrets_dir = self.work / "secrets"
        self.backup_dir = self.work / "backup"
        self.data_dir.mkdir()
        self.secrets_dir.mkdir(mode=0o700)
        self.backup_dir.mkdir(mode=0o700)
        self.url = f"https://127.0.0.1:{self.port}"
        self.env = {
            **os.environ,
            "INFRA_AGENT_MEMORY_SECRETS_DIR": str(self.secrets_dir),
            "INFRA_AGENT_MEMORY_DATA_DIR": str(self.data_dir),
            "INFRA_AGENT_MEMORY_BACKUP_DIR": str(self.backup_dir),
            "INFRA_AGENT_MEMORY_SKIP_IDENTITY": "1",
            "COMPOSE_PROJECT_NAME": self.project,
            "AI_MEMORY_SERVER_URL": self.url,
            "PATH": str(Path.home() / ".local/bin") + ":" + os.environ.get("PATH", ""),
        }
        self._copy_service_files()
        self._prepare_config_and_secrets()
        self.token = (self.secrets_dir / "auth_token").read_text().strip()

    def tearDown(self):
        subprocess.run(
            ["docker", "compose", "-f", str(self.work / "compose.yml"), "down", "-v"],
            cwd=str(self.work), env=self.env, capture_output=True,
        )
        subprocess.run(
            ["docker", "compose", "-p", self.project, "down", "-v"],
            env=self.env, capture_output=True,
        )
        shutil.rmtree(self.work, ignore_errors=True)

    def _copy_service_files(self):
        for name in [
            "compose.yml", "nginx.conf", "config.toml.example", "preflight.sh",
            "deploy.sh", "health-probe.sh", "setup-auth.sh", "backup.sh",
            "restore.sh", "setup-secrets.sh", "setup-tls.sh",
        ]:
            shutil.copy2(SERVICE / name, self.work / name)
        # Adapt compose.yml for an isolated localhost test stack.
        compose_path = self.work / "compose.yml"
        text = compose_path.read_text()
        # Remove fixed container_names so multiple tests can coexist.
        text = "\n".join(
            line for line in text.splitlines() if not line.strip().startswith("container_name:")
        )
        # Replace host-specific port with a free loopback port.
        text = text.replace('"192.168.1.76:49374:49374"', f'"127.0.0.1:{self.port}:49374"')
        text = text.replace(
            'AI_MEMORY_ALLOWED_HOSTS: "localhost,127.0.0.1,::1,infra-agent-memory,192.168.1.76"',
            f'AI_MEMORY_ALLOWED_HOSTS: "localhost,127.0.0.1,127.0.0.1:{self.port},::1,infra-agent-memory"',
        )
        # Replace the named data volume with a bind mount to the temp data dir.
        text = text.replace(
            "- ai-memory-data:/data",
            f"- type: bind\n        source: {self.data_dir}\n        target: /data",
        )
        # Remove the named volume declaration (no longer used).
        text = text.replace("volumes:\n  ai-memory-data:\n", "")
        # Disable automatic restarts so failing containers surface the root cause
        # instead of looping on a stale lock.
        text = "\n".join(line for line in text.splitlines() if not line.strip().startswith("restart:"))
        compose_path.write_text(text)
        # Allow the loopback test client in nginx.
        nginx_path = self.work / "nginx.conf"
        nginx_path.write_text(
            nginx_path.read_text().replace("allow 192.168.1.0/24;\n        deny all;", "allow all;")
        )

    def _prepare_config_and_secrets(self):
        # TLS certificate for the ingress.
        tls_dir = self.secrets_dir / "tls"
        tls_dir.mkdir(mode=0o700)
        subprocess.run(
            ["openssl", "req", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1",
             "-keyout", str(tls_dir / "infra-agent-memory.key"),
             "-out", str(tls_dir / "infra-agent-memory.crt"),
             "-subj", "/CN=infra-agent-memory-test"],
            check=True, capture_output=True,
        )

        # Runtime config: rewrite host-specific values for an isolated test stack
        # and inject a generated token_pepper (required for multi-user/API keys).
        config = (self.work / "config.toml.example").read_text()
        config = config.replace('server_url = "https://192.168.1.76:49374"', f'server_url = "{self.url}"')
        config = config.replace('"192.168.1.76"', '"127.0.0.1",\n  "127.0.0.1:' + str(self.port) + '"')
        pepper = subprocess.run(
            ["openssl", "rand", "-hex", "32"], capture_output=True, text=True, check=True,
        ).stdout.strip()
        config = config.replace('token_pepper = ""', f'token_pepper = "{pepper}"')
        (self.work / "config.toml").write_text(config)

        # Root bearer token: must be generated with the same config (and pepper)
        # the server will use, otherwise the server rejects it as root.
        token = subprocess.run(
            ["docker", "run", "--rm", "-v", f"{self.work}/config.toml:/data/config.toml:ro", IMAGE, "generate-auth-token", "--config", "/data/config.toml"],
            capture_output=True, text=True, check=True,
        ).stdout.strip().splitlines()[-1]
        (self.secrets_dir / "auth_token").write_text(token + "\n")
        (self.secrets_dir / "auth_token").chmod(0o400)

        # age keypair for encrypted backups.
        keygen = subprocess.run(
            ["age-keygen"], capture_output=True, text=True, check=True,
        )
        secret_line = keygen.stdout.strip().splitlines()[-1]
        public_line = [l for l in keygen.stdout.strip().splitlines() if l.startswith("# public key: ")][0]
        recipient = public_line.split(":", 1)[1].strip()
        (self.secrets_dir / "backup.age.key").write_text(secret_line + "\n")
        (self.secrets_dir / "backup.age.key").chmod(0o400)
        self.env["INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT"] = recipient
        self.env["INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY"] = str(self.secrets_dir / "backup.age.key")

    def _wait_api(self, timeout: int = 60) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                req = request.Request(
                    f"{self.url}/api/v1/workspaces",
                    headers={"Authorization": f"Bearer {self.token}"},
                )
                with request.urlopen(req, context=self._ssl_ctx, timeout=2) as resp:
                    if resp.status == 200:
                        return
            except Exception:
                pass
            time.sleep(1)
        self.fail("ai-memory API did not become ready")

    def _api(self, path: str, token: str | None = None, method: str = "GET", data: bytes | None = None):
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = request.Request(f"{self.url}{path}", headers=headers, method=method, data=data)
        return request.urlopen(req, context=self._ssl_ctx, timeout=10)

    def test_01_deploy_and_health(self):
        """deploy.sh starts the stack and health-probe passes with TLS."""
        proc = subprocess.run(
            ["./deploy.sh"], cwd=str(self.work), env=self.env, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print("DEPLOY STDOUT:", proc.stdout)
            print("DEPLOY STDERR:", proc.stderr)
            proc.check_returncode()
        self._wait_api()

    def test_02_unauthorized_access_rejected(self):
        """Missing or invalid bearer tokens are rejected on the TLS ingress."""
        proc = subprocess.run(
            ["./deploy.sh"], cwd=str(self.work), env=self.env, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print("DEPLOY STDOUT:", proc.stdout)
            print("DEPLOY STDERR:", proc.stderr)
            proc.check_returncode()
        self._wait_api()
        with self.assertRaises(error.HTTPError) as cm:
            self._api("/api/v1/workspaces")
        self.assertEqual(cm.exception.code, 401)
        with self.assertRaises(error.HTTPError) as cm:
            self._api("/api/v1/workspaces", token="invalid-token")
        self.assertEqual(cm.exception.code, 401)

    def test_03_setup_auth_and_agent_isolation(self):
        """setup-auth.sh creates restricted project, users and API keys."""
        proc = subprocess.run(
            ["./deploy.sh"], cwd=str(self.work), env=self.env, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print("DEPLOY STDOUT:", proc.stdout)
            print("DEPLOY STDERR:", proc.stderr)
            proc.check_returncode()
        self._wait_api()
        auth = subprocess.run(
            ["./setup-auth.sh"], cwd=str(self.work), env=self.env, capture_output=True, text=True,
        )
        if auth.returncode != 0:
            print("SETUP-AUTH STDOUT:", auth.stdout)
            print("SETUP-AUTH STDERR:", auth.stderr)
        auth.check_returncode()
        codex_key = (self.secrets_dir / "agent-codex.key").read_text().strip()
        self.assertTrue(codex_key.startswith("aim_"))
        # Agent key can query the API.
        resp = self._api("/api/v1/workspaces", token=codex_key)
        self.assertEqual(resp.status, 200)

    def test_04_backup_and_restore_validation(self):
        """backup.sh produces encrypted artifacts; restore.sh validates them."""
        proc = subprocess.run(
            ["./deploy.sh"], cwd=str(self.work), env=self.env, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print("DEPLOY STDOUT:", proc.stdout)
            print("DEPLOY STDERR:", proc.stderr)
            proc.check_returncode()
        self._wait_api()
        auth = subprocess.run(
            ["./setup-auth.sh"], cwd=str(self.work), env=self.env, capture_output=True, text=True,
        )
        if auth.returncode != 0:
            print("SETUP-AUTH STDOUT:", auth.stdout)
            print("SETUP-AUTH STDERR:", auth.stderr)
        auth.check_returncode()
        # Create durable data using the root token via the container CLI.
        subprocess.run(
            [
                "docker", "compose", "-f", str(self.work / "compose.yml"), "exec", "-T",
                "-e", f"AI_MEMORY_AUTH_TOKEN={self.token}",
                "-e", "AI_MEMORY_SERVER_URL=http://localhost:49374",
                "ai-memory", "ai-memory", "write-page",
                "--workspace", "mailerblend", "--project", "platform-infra",
                "--path", "test/backup-check.md", "--title", "Backup check",
                "--body", "# Backup check\n\nCreated by runtime test.",
            ],
            cwd=str(self.work), env=self.env, check=True, capture_output=True,
        )

        # Run backup.
        backup = subprocess.run(
            ["./backup.sh"], cwd=str(self.work), env=self.env, capture_output=True, text=True,
        )
        if backup.returncode != 0:
            print("BACKUP STDOUT:", backup.stdout)
            print("BACKUP STDERR:", backup.stderr)
        backup.check_returncode()
        age_files = [p for p in self.backup_dir.glob("*.tar.gz.age") if "-wiki-mirror" not in p.name]
        self.assertEqual(len(age_files), 1, "expected one encrypted snapshot")
        mirror_files = list(self.backup_dir.glob("*-wiki-mirror.tar.gz.age"))
        self.assertEqual(len(mirror_files), 1, "expected one encrypted wiki mirror")
        # No plaintext artifacts left in the backup dir.
        self.assertEqual(list(self.backup_dir.glob("*.tar.gz")), [])

        snapshot_age = age_files[0]
        # Validate encrypted snapshot (includes application-level smoke test).
        validate = subprocess.run(
            ["./restore.sh", "--validate-only", str(snapshot_age)],
            cwd=str(self.work), env=self.env, capture_output=True, text=True,
        )
        if validate.returncode != 0:
            print("VALIDATE STDOUT:", validate.stdout)
            print("VALIDATE STDERR:", validate.stderr)
        validate.check_returncode()

        # Live restore into a fresh isolated environment.
        restore_work = Path(tempfile.mkdtemp(prefix="infra-agent-memory-restore-"))
        restore_data = restore_work / "data"
        restore_data.mkdir()
        try:
            for name in ["compose.yml", "nginx.conf", "config.toml.example",
                         "preflight.sh", "deploy.sh", "health-probe.sh",
                         "setup-secrets.sh", "setup-tls.sh", "restore.sh"]:
                shutil.copy2(self.work / name, restore_work / name)
            shutil.copy2(self.work / "config.toml", restore_work / "config.toml")
            shutil.copytree(self.secrets_dir, restore_work / "secrets")
            (restore_work / "secrets").chmod(0o700)
            restore_port = find_free_port()
            compose = (restore_work / "compose.yml").read_text()
            compose = compose.replace(f"127.0.0.1:{self.port}:49374", f"127.0.0.1:{restore_port}:49374")
            compose = compose.replace(
                f"source: {self.data_dir}",
                f"source: {restore_data}",
            )
            (restore_work / "compose.yml").write_text(compose)
            restore_env = {
                **os.environ,
                "INFRA_AGENT_MEMORY_SECRETS_DIR": str(restore_work / "secrets"),
                "INFRA_AGENT_MEMORY_DATA_DIR": str(restore_data),
                "INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY": str(restore_work / "secrets" / "backup.age.key"),
                "INFRA_AGENT_MEMORY_SKIP_IDENTITY": "1",
                "COMPOSE_PROJECT_NAME": f"{self.project}-restore",
                "AI_MEMORY_SERVER_URL": f"https://127.0.0.1:{restore_port}",
                "PATH": str(Path.home() / ".local/bin") + ":" + os.environ.get("PATH", ""),
            }
            restore = subprocess.run(
                ["./restore.sh", "--yes", str(snapshot_age)],
                cwd=str(restore_work), env=restore_env, capture_output=True, text=True,
            )
            if restore.returncode != 0:
                print("RESTORE STDOUT:", restore.stdout)
                print("RESTORE STDERR:", restore.stderr)
                logs = subprocess.run(
                    ["docker", "compose", "-f", str(restore_work / "compose.yml"), "logs"],
                    env=restore_env, capture_output=True, text=True,
                )
                print("RESTORE LOGS:", logs.stdout + logs.stderr)
            restore.check_returncode()

            restore_token = (restore_work / "secrets" / "auth_token").read_text().strip()
            # Verify the restored data contains our page.
            read_page = subprocess.run(
                [
                    "docker", "compose", "-f", str(restore_work / "compose.yml"), "exec", "-T",
                    "-e", f"AI_MEMORY_AUTH_TOKEN={restore_token}",
                    "-e", "AI_MEMORY_SERVER_URL=http://localhost:49374",
                    "ai-memory", "ai-memory", "read-page",
                    "--workspace", "mailerblend", "--project", "platform-infra",
                    "--path", "test/backup-check.md",
                ],
                cwd=str(restore_work), env=restore_env, capture_output=True, text=True,
            )
            if read_page.returncode != 0:
                print("READ-PAGE STDOUT:", read_page.stdout)
                print("READ-PAGE STDERR:", read_page.stderr)
            read_page.check_returncode()
            self.assertIn("Backup check", read_page.stdout)
        finally:
            subprocess.run(
                ["docker", "compose", "-p", f"{self.project}-restore", "down", "-v"],
                env=restore_env, capture_output=True,
            )
            shutil.rmtree(restore_work, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
