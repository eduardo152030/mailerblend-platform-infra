import hashlib
import json
import os
import pathlib
import stat
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "services/infra-pulpo/agent-notifications/deploy-workflow.py"
WORKFLOW = ROOT / "services/infra-pulpo/workflows/AI Agent Notifications - EVA Telegram.json"


class Handler(BaseHTTPRequestHandler):
    calls = []
    stored = None

    def log_message(self, *args):
        pass

    def reply(self, body, status=200):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        type(self).calls.append(("GET", self.path))
        if self.path.startswith("/api/v1/workflows/existing"):
            return self.reply(self.stored or json.loads(WORKFLOW.read_text()))
        if "cursor=cursor1" in self.path:
            return self.reply({"data": [{"id": "existing", "name": "AI Agent Notifications - EVA Telegram"}], "nextCursor": None})
        return self.reply({"data": [], "nextCursor": "cursor1"})

    def do_PUT(self):
        type(self).calls.append(("PUT", self.path))
        type(self).stored = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        return self.reply({"id": "existing", "name": "AI Agent Notifications - EVA Telegram", "active": False})

    def do_POST(self):
        type(self).calls.append(("POST", self.path))
        return self.reply({"id": "existing", "name": "AI Agent Notifications - EVA Telegram", "active": False})


class DeploymentTests(unittest.TestCase):
    def test_paginated_update_put_backup_and_safe_deactivation(self):
        Handler.calls = []
        Handler.stored = None
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            env = os.environ.copy()
            env.update({
                "N8N_API_URL": f"http://127.0.0.1:{server.server_port}/api/v1",
                "N8N_API_KEY": "synthetic-ci-key", "N8N_HEADER_AUTH_CREDENTIAL_ID": "credential-qa",
            })
            result = subprocess.run(["python3", str(SCRIPT), str(WORKFLOW), "--backup-dir", directory],
                                    env=env, text=True, capture_output=True, timeout=20)
            command = ["python3", str(SCRIPT), str(WORKFLOW), "--backup-dir", directory,
                       "--workflow-id", "existing", "--sha256", hashlib.sha256(WORKFLOW.read_bytes()).hexdigest()]
            retry = subprocess.run(command, env=env, text=True, capture_output=True, timeout=20)
            command[-1] = "0" * 64
            rejected = subprocess.run(command, env=env, text=True, capture_output=True, timeout=20)
            server.shutdown()
            server.server_close()
            self.assertEqual(0, result.returncode, result.stderr)
            methods = [method for method, _ in Handler.calls]
            self.assertEqual(0, retry.returncode, retry.stderr)
            self.assertIn("digest mismatch", rejected.stderr)
            self.assertEqual(1, methods.count("PUT"))
            self.assertNotIn("POST", methods)
            self.assertNotIn("PATCH", methods)
            self.assertTrue(any("cursor=cursor1" in path for _, path in Handler.calls))
            backup = next(pathlib.Path(directory).glob("*.json"))
            self.assertEqual(stat.S_IRUSR | stat.S_IWUSR, stat.S_IMODE(backup.stat().st_mode))
            self.assertIn('"active": false', result.stdout)


if __name__ == "__main__":
    unittest.main()
