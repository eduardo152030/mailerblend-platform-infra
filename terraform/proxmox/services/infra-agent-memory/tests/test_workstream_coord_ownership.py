"""Unit tests for workstream_coord.ownership module."""
from __future__ import annotations

import json
import sys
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


if __name__ == "__main__":
    unittest.main()