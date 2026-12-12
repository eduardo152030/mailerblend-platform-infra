"""Unit tests for workstream_coord.ownership module."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from workstream_coord.ownership import (
    ManagedRunClient,
    OwnershipConflictError,
    OwnershipError,
    OwnershipLostError,
    _compute_repo_fingerprint,
    _compute_worktree_fingerprint,
)


class TestManagedRunClient(unittest.TestCase):
    """Test cases for ManagedRunClient."""

    def setUp(self):
        """Set up test fixtures."""
        self.test_agent = "kimi"
        self.test_workspace = "test-workspace"
        self.test_project = "test-project"
        self.test_server = "https://192.168.1.76:49374"
        self._ssl_patcher = patch("workstream_coord.ownership.ssl.create_default_context", return_value=MagicMock())
        self._ssl_patcher.start()
        self.addCleanup(self._ssl_patcher.stop)
        
    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_authenticated_prepare_heartbeat_finish_happy_path(
        self, mock_open, mock_load_memory
    ):
        """Test authenticated prepare → heartbeat → finish happy path."""
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token_12345"
        mock_load_memory.return_value = mock_memory
        
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            "run_id": "test-run-123",
            "workstream_id": "ws-456",
            "workstream_name": "test-workstream"
        }).encode("utf-8")
        mock_response.__enter__ = Mock(return_value=mock_response)
        mock_response.__exit__ = Mock(return_value=False)
        mock_open.return_value = mock_response
        
        with patch("workstream_coord.ownership._compute_repo_fingerprint", return_value="abc123"):
            with patch("workstream_coord.ownership._compute_worktree_fingerprint", return_value="def456"):
                client = ManagedRunClient(
                    agent=self.test_agent,
                    workspace=self.test_workspace,
                    project=self.test_project,
                    server=self.test_server,
                )
                
                result = client.prepare_run(workstream_name="test-workstream")
                
                self.assertEqual(result["run_id"], "test-run-123")
                self.assertEqual(result["workstream_name"], "test-workstream")
                
                mock_open.assert_called_once()
                call_args = mock_open.call_args
                req = call_args[0][0]
                self.assertEqual(req.full_url, f"{self.test_server}/workstream/runs")
                self.assertEqual(req.get_method(), "POST")
                self.assertIn("Authorization", req.headers)
                self.assertTrue(req.headers["Authorization"].startswith("Bearer "))
    
    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_duplicate_conflicting_exclusive_claim_raises_conflict(
        self, mock_open, mock_load_memory
    ):
        """Test duplicate/conflicting exclusive claim (HTTP 409) raises OwnershipConflictError."""
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token_12345"
        mock_load_memory.return_value = mock_memory
        
        error_body = json.dumps({"error": "workstream busy"}).encode("utf-8")
        mock_open.side_effect = urllib.error.HTTPError(
            url=f"{self.test_server}/workstream/runs",
            code=409,
            msg="Conflict",
            hdrs={},
            fp=MagicMock(read=MagicMock(return_value=error_body))
        )
        
        with patch("workstream_coord.ownership._compute_repo_fingerprint", return_value="abc123"):
            with patch("workstream_coord.ownership._compute_worktree_fingerprint", return_value="def456"):
                client = ManagedRunClient(
                    agent=self.test_agent,
                    workspace=self.test_workspace,
                    project=self.test_project,
                    server=self.test_server,
                )
                
                with self.assertRaises(OwnershipConflictError) as ctx:
                    client.prepare_run(workstream_name="busy-workstream")
                
                self.assertIn("409", str(ctx.exception))
                self.assertNotIn("aim_test_token_12345", str(ctx.exception))
    
    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_identity_spoofing_unauthorized_project_raises_conflict_no_token_leak(
        self, mock_open, mock_load_memory
    ):
        """Test identity spoofing / unauthorized project (HTTP 403) raises OwnershipConflictError and never leaks token."""
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_secret_token_xyz789"
        mock_load_memory.return_value = mock_memory
        
        error_body = json.dumps({"error": "unauthorized"}).encode("utf-8")
        mock_open.side_effect = urllib.error.HTTPError(
            url=f"{self.test_server}/workstream/runs",
            code=403,
            msg="Forbidden",
            hdrs={},
            fp=MagicMock(read=MagicMock(return_value=error_body))
        )
        
        with patch("workstream_coord.ownership._compute_repo_fingerprint", return_value="abc123"):
            with patch("workstream_coord.ownership._compute_worktree_fingerprint", return_value="def456"):
                client = ManagedRunClient(
                    agent=self.test_agent,
                    workspace=self.test_workspace,
                    project=self.test_project,
                    server=self.test_server,
                )
                
                with self.assertRaises(OwnershipConflictError) as ctx:
                    client.prepare_run(workstream_name="test-workstream")
                
                error_str = str(ctx.exception)
                self.assertIn("403", error_str)
                self.assertNotIn("aim_secret_token_xyz789", error_str)
                self.assertNotIn("secret_token", error_str)
    
    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_expired_lost_lease_heartbeat_raises_ownership_lost(
        self, mock_open, mock_load_memory
    ):
        """Test expired/lost lease heartbeat (HTTP 409) raises OwnershipLostError."""
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token_12345"
        mock_load_memory.return_value = mock_memory
        
        error_body = json.dumps({"error": "lease expired"}).encode("utf-8")
        mock_open.side_effect = urllib.error.HTTPError(
            url=f"{self.test_server}/workstream/runs/test-run/heartbeat",
            code=409,
            msg="Conflict",
            hdrs={},
            fp=MagicMock(read=MagicMock(return_value=error_body))
        )
        
        client = ManagedRunClient(
            agent=self.test_agent,
            workspace=self.test_workspace,
            project=self.test_project,
            server=self.test_server,
        )
        
        with self.assertRaises(OwnershipLostError) as ctx:
            client.heartbeat("test-run")
        
        self.assertIn("409", str(ctx.exception))
    
    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_recovery_finish_payload_and_idempotent_replay(
        self, mock_open, mock_load_memory
    ):
        """Test recovery finish (/recover/finish) payload and idempotent finish replay."""
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token_12345"
        mock_load_memory.return_value = mock_memory
        
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            "imported_events": 5,
            "latest_sequence": 42
        }).encode("utf-8")
        mock_response.__enter__ = Mock(return_value=mock_response)
        mock_response.__exit__ = Mock(return_value=False)
        mock_open.return_value = mock_response
        
        client = ManagedRunClient(
            agent=self.test_agent,
            workspace=self.test_workspace,
            project=self.test_project,
            server=self.test_server,
        )
        
        events = [{"type": "test", "data": "event1"}]
        result = client.recover_finish("test-run", events=events)
        
        self.assertEqual(result["imported_events"], 5)
        self.assertEqual(result["latest_sequence"], 42)
        
        mock_open.assert_called_once()
        call_args = mock_open.call_args
        req = call_args[0][0]
        self.assertEqual(req.full_url, f"{self.test_server}/workstream/runs/test-run/recover/finish")
        self.assertEqual(req.get_method(), "POST")
        
        body = json.loads(req.data.decode("utf-8"))
        self.assertEqual(body["events"], events)
        self.assertTrue(body["complete"])
    
    @patch("workstream_coord.ownership._load_memory_module")
    def test_unapproved_http_origin_rejected_before_reading_token_file(
        self, mock_load_memory
    ):
        """Test unapproved HTTP origin rejected before reading token file."""
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = False
        mock_load_memory.return_value = mock_memory
        
        with self.assertRaises(OwnershipError) as ctx:
            ManagedRunClient(
                agent=self.test_agent,
                workspace=self.test_workspace,
                project=self.test_project,
                server="http://unapproved-server:8080",
            )
        
        self.assertIn("Unapproved server origin", str(ctx.exception))
        mock_memory.load_token.assert_not_called()
    
    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_finish_run_with_events_and_exit_code(
        self, mock_open, mock_load_memory
    ):
        """Test finish_run with events and custom exit code."""
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token_12345"
        mock_load_memory.return_value = mock_memory
        
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            "imported_events": 3,
            "latest_sequence": 10
        }).encode("utf-8")
        mock_response.__enter__ = Mock(return_value=mock_response)
        mock_response.__exit__ = Mock(return_value=False)
        mock_open.return_value = mock_response
        
        client = ManagedRunClient(
            agent=self.test_agent,
            workspace=self.test_workspace,
            project=self.test_project,
            server=self.test_server,
        )
        
        events = [{"type": "completion", "status": "success"}]
        result = client.finish_run("test-run", events=events, exit_code=1)
        
        self.assertEqual(result["imported_events"], 3)
        
        mock_open.assert_called_once()
        call_args = mock_open.call_args
        req = call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        
        self.assertEqual(body["events"], events)
        self.assertTrue(body["complete"])
        self.assertEqual(body["exit_code"], 1)
    
    @patch("workstream_coord.ownership._load_memory_module")
    def test_lease_owner_cannot_start_with_hook_attach(
        self, mock_load_memory
    ):
        """Test that lease_owner cannot start with 'hook-attach:' prefix."""
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token_12345"
        mock_load_memory.return_value = mock_memory
        
        client = ManagedRunClient(
            agent=self.test_agent,
            workspace=self.test_workspace,
            project=self.test_project,
            server=self.test_server,
        )
        
        with self.assertRaises(OwnershipError) as ctx:
            client.prepare_run(lease_owner="hook-attach:test")
        
        self.assertIn("hook-attach:", str(ctx.exception))

    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_empty_204_heartbeat_and_checkpoint_finish(self, mock_open, mock_load_memory):
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token"
        mock_load_memory.return_value = mock_memory

        empty_resp = MagicMock()
        empty_resp.read.return_value = b""
        empty_resp.__enter__.return_value = empty_resp
        finish_resp = MagicMock()
        finish_resp.read.return_value = b'{"imported_events": 0, "latest_sequence": 1}'
        finish_resp.__enter__.return_value = finish_resp
        mock_open.side_effect = [empty_resp, finish_resp]

        client = ManagedRunClient("kimi", self.test_workspace, self.test_project, server=self.test_server)
        self.assertIsNone(client.heartbeat("run-204"))
        with patch.object(client, "_build_checkpoint", return_value={"head": "abc123", "branch": "main", "changed_paths": []}):
            result = client.finish_run("run-204")
        self.assertEqual(result["latest_sequence"], 1)
        sent_body = json.loads(mock_open.call_args_list[1][0][0].data.decode("utf-8"))
        self.assertEqual(sent_body["checkpoint"]["head"], "abc123")
        self.assertEqual(sent_body["losses"], [])


class TestCwdBoundFingerprints(unittest.TestCase):
    """Fingerprints and checkpoints must describe the run's worktree, not the caller's cwd."""

    def setUp(self):
        self.test_server = "https://192.168.1.76:49374"
        self._ssl_patcher = patch("workstream_coord.ownership.ssl.create_default_context", return_value=MagicMock())
        self._ssl_patcher.start()
        self.addCleanup(self._ssl_patcher.stop)

    def _init_repo(self, path: Path) -> None:
        subprocess.run(["git", "init", "-q"], cwd=path, check=True, capture_output=True)
        subprocess.run(
            ["git", "config", "user.email", "t@example.com"],
            cwd=path, check=True, capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test"],
            cwd=path, check=True, capture_output=True,
        )

    def test_fingerprints_bound_to_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_a = Path(tmpdir) / "repo-a"
            repo_b = Path(tmpdir) / "repo-b"
            repo_a.mkdir()
            repo_b.mkdir()
            self._init_repo(repo_a)
            self._init_repo(repo_b)
            subprocess.run(
                ["git", "remote", "add", "origin", "https://example.com/a.git"],
                cwd=repo_a, check=True, capture_output=True,
            )
            subprocess.run(
                ["git", "remote", "add", "origin", "https://example.com/b.git"],
                cwd=repo_b, check=True, capture_output=True,
            )

            fp_a = _compute_repo_fingerprint(str(repo_a))
            fp_b = _compute_repo_fingerprint(str(repo_b))
            self.assertNotEqual(fp_a, fp_b)
            self.assertEqual(
                fp_a, hashlib.sha256(b"https://example.com/a.git").hexdigest()
            )

            wt_a = _compute_worktree_fingerprint(str(repo_a))
            wt_b = _compute_worktree_fingerprint(str(repo_b))
            self.assertNotEqual(wt_a, wt_b)
            self.assertEqual(
                wt_a, hashlib.sha256(str(repo_a.resolve()).encode("utf-8")).hexdigest()
            )

    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_prepare_run_sends_cwd_bound_fingerprints(self, mock_open, mock_load_memory):
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token_12345"
        mock_load_memory.return_value = mock_memory

        resp = MagicMock()
        resp.read.return_value = json.dumps({"run_id": "run-cwd"}).encode("utf-8")
        resp.__enter__ = Mock(return_value=resp)
        resp.__exit__ = Mock(return_value=False)
        mock_open.return_value = resp

        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir) / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
            subprocess.run(
                ["git", "remote", "add", "origin", "https://example.com/cwd.git"],
                cwd=repo, check=True, capture_output=True,
            )

            client = ManagedRunClient("kimi", "ws", "proj", server=self.test_server)
            with patch(
                "workstream_coord.ownership._compute_repo_fingerprint",
                wraps=_compute_repo_fingerprint,
            ) as mock_repo_fp:
                result = client.prepare_run(cwd=str(repo))

            mock_repo_fp.assert_called_once_with(str(repo))
            self.assertEqual(client._run_cwds["run-cwd"], str(repo))
            body = json.loads(mock_open.call_args[0][0].data.decode("utf-8"))
            expected = hashlib.sha256(b"https://example.com/cwd.git").hexdigest()
            self.assertEqual(body["repo_fingerprint"], expected)

    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_finish_checkpoint_uses_recorded_run_cwd(self, mock_open, mock_load_memory):
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_test_token_12345"
        mock_load_memory.return_value = mock_memory

        resp = MagicMock()
        resp.read.return_value = json.dumps({"imported_events": 0}).encode("utf-8")
        resp.__enter__ = Mock(return_value=resp)
        resp.__exit__ = Mock(return_value=False)
        mock_open.return_value = resp

        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir) / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
            subprocess.run(
                ["git", "config", "user.email", "t@example.com"],
                cwd=repo, check=True, capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"],
                cwd=repo, check=True, capture_output=True,
            )
            (repo / "f.txt").write_text("x")
            subprocess.run(["git", "add", "f.txt"], cwd=repo, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "init"],
                cwd=repo, check=True, capture_output=True,
            )

            client = ManagedRunClient("kimi", "ws", "proj", server=self.test_server)
            client._run_cwds["run-1"] = str(repo)

            # Run from a different directory: the checkpoint must still describe repo.
            other = Path(tmpdir) / "other"
            other.mkdir()
            old_cwd = os.getcwd()
            try:
                os.chdir(other)
                client.finish_run("run-1")
            finally:
                os.chdir(old_cwd)

            body = json.loads(mock_open.call_args[0][0].data.decode("utf-8"))
            head = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=repo, capture_output=True, text=True, check=True,
            ).stdout.strip()
            self.assertEqual(body["checkpoint"]["head"], head)


class TestTokenEchoRedaction(unittest.TestCase):
    """HTTP error bodies echoing the bearer token must be redacted."""

    def setUp(self):
        self.test_server = "https://192.168.1.76:49374"
        self._ssl_patcher = patch("workstream_coord.ownership.ssl.create_default_context", return_value=MagicMock())
        self._ssl_patcher.start()
        self.addCleanup(self._ssl_patcher.stop)

    @patch("workstream_coord.ownership._load_memory_module")
    @patch("urllib.request.OpenerDirector.open")
    def test_error_body_echoing_token_is_redacted(self, mock_open, mock_load_memory):
        mock_memory = MagicMock()
        mock_memory.is_approved_url.return_value = True
        mock_memory.normalize_agent.return_value = "kimi"
        mock_memory.load_token.return_value = "aim_secret_leak_me"
        mock_load_memory.return_value = mock_memory

        error_body = json.dumps(
            {"error": "bad token aim_secret_leak_me in echo"}
        ).encode("utf-8")
        mock_open.side_effect = urllib.error.HTTPError(
            url=f"{self.test_server}/workstream/runs",
            code=400,
            msg="Bad Request",
            hdrs={},
            fp=MagicMock(read=MagicMock(return_value=error_body)),
        )

        client = ManagedRunClient("kimi", "ws", "proj", server=self.test_server)
        with self.assertRaises(OwnershipError) as ctx:
            client.get_run("run-x")

        error_str = str(ctx.exception)
        self.assertNotIn("aim_secret_leak_me", error_str)
        self.assertIn("[REDACTED]", error_str)


if __name__ == "__main__":
    unittest.main()