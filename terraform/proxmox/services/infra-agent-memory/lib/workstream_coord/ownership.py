"""Authenticated CT640 managed-run ownership client for workstream coordination.

Reuses bin/memory's approved-origin, credential-file checks, and agent normalization.
Never prints or logs bearer tokens.
"""
from __future__ import annotations

import hashlib
import importlib.machinery
import json
import os
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from uuid import uuid4


class OwnershipError(Exception):
    """Base exception for ownership client errors."""
    pass


class OwnershipConflictError(OwnershipError):
    """Raised when there's a conflict with existing run ownership (HTTP 403/409)."""
    pass


class OwnershipLostError(OwnershipError):
    """Raised when run ownership is lost or expired (HTTP 403/404/409 on heartbeat)."""
    pass


def _load_memory_module():
    """Dynamically load bin/memory module to reuse auth logic."""
    memory_path = Path(__file__).resolve().parents[2] / "bin" / "memory"
    if not memory_path.exists():
        raise OwnershipError(f"Cannot find bin/memory at {memory_path}")
    
    loader = importlib.machinery.SourceFileLoader("memory_client", str(memory_path))
    spec = importlib.util.spec_from_loader("memory_client", loader)
    if spec is None:
        raise OwnershipError("Failed to create module spec for bin/memory")
    
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def _compute_repo_fingerprint(cwd: str | None = None) -> str:
    """Compute SHA-256 fingerprint of git common dir / origin remote for cwd."""
    try:
        result = subprocess.run(
            ["git", "config", "--get", "remote.origin.url"],
            capture_output=True,
            text=True,
            timeout=5,
            cwd=cwd,
        )
        if result.returncode == 0 and result.stdout.strip():
            origin_url = result.stdout.strip()
            return hashlib.sha256(origin_url.encode("utf-8")).hexdigest()
    except Exception:
        pass
    
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            timeout=5,
            cwd=cwd,
        )
        if result.returncode == 0 and result.stdout.strip():
            git_dir = result.stdout.strip()
            return hashlib.sha256(git_dir.encode("utf-8")).hexdigest()
    except Exception:
        pass
    
    raise OwnershipError("Cannot compute repo fingerprint: not in a git repository")


def _compute_worktree_fingerprint(cwd: str | None = None) -> str:
    """Compute SHA-256 fingerprint of worktree toplevel for cwd."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=5,
            cwd=cwd,
        )
        if result.returncode == 0 and result.stdout.strip():
            toplevel = result.stdout.strip()
            return hashlib.sha256(toplevel.encode("utf-8")).hexdigest()
    except Exception:
        pass
    
    raise OwnershipError("Cannot compute worktree fingerprint: not in a git repository")


class ManagedRunClient:
    """Authenticated client for CT640 managed-run ownership operations."""

    def __init__(
        self,
        agent: str,
        workspace: str,
        project: str,
        server: str = "https://192.168.1.76:49374",
        ca_file: Path | None = None,
        config_dir: Path | None = None,
        harness_kind: str = "codex",
    ):
        self.harness_kind = harness_kind
        self.agent_raw = agent
        self.workspace = workspace
        self.project = project
        self.server = server.rstrip("/")
        
        memory_module = _load_memory_module()
        self._memory = memory_module
        
        if not memory_module.is_approved_url(self.server):
            raise OwnershipError(f"Unapproved server origin: {self.server}")
        
        try:
            self.agent = memory_module.normalize_agent(agent)
        except Exception as exc:
            raise OwnershipError(f"Invalid agent '{agent}': {exc}") from exc
        
        if config_dir is None:
            config_dir = Path(os.getenv("AI_MEMORY_CONFIG_DIR", memory_module.DEFAULT_CONFIG_DIR))
        
        self.config_dir = config_dir
        self.ca_file = ca_file or (config_dir / "ca.crt")
        self.token_file = config_dir / f"agent-{self.agent}.key"
        self._run_cwds: dict[str, str] = {}
        
        try:
            self.token = memory_module.load_token(self.token_file)
        except Exception as exc:
            raise OwnershipError(f"Failed to load token: {exc}") from exc

    def _make_request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        timeout: int = 15,
    ) -> dict[str, Any]:
        """Make authenticated HTTP request to CT640 server."""
        url = f"{self.server}{path}"
        
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        
        try:
            memory_module = self._memory
            memory_module.validate_credential_file(self.ca_file, 0o644)
            
            ctx = ssl.create_default_context(cafile=str(self.ca_file))
            opener = urllib.request.build_opener(
                memory_module.NoRedirectHandler(),
                urllib.request.HTTPSHandler(context=ctx),
            )
            
            with opener.open(req, timeout=timeout) as resp:
                body_text = resp.read().decode("utf-8")
                if not body_text.strip():
                    return {}
                return json.loads(body_text)
                
        except urllib.error.HTTPError as exc:
            try:
                error_body = exc.read().decode("utf-8")[:200]
            except Exception:
                error_body = ""
            # Never echo credentials back through exception messages.
            for secret in (self.token, headers["Authorization"]):
                if secret and secret in error_body:
                    error_body = error_body.replace(secret, "[REDACTED]")
            
            if exc.code in (403, 409):
                raise OwnershipConflictError(
                    f"HTTP {exc.code}: {error_body}"
                ) from exc
            elif exc.code == 404:
                raise OwnershipLostError(f"Run not found: HTTP 404") from exc
            else:
                raise OwnershipError(f"HTTP {exc.code}: {error_body}") from exc
                
        except Exception as exc:
            if isinstance(exc, (OwnershipConflictError, OwnershipLostError)):
                raise
            raise OwnershipError(f"Request failed: {exc}") from exc

    def prepare_run(
        self,
        workstream_name: str | None = None,
        new: bool = False,
        cwd: str | None = None,
        lease_owner: str | None = None,
    ) -> dict[str, Any]:
        """Prepare a managed run for the workstream.
        
        Args:
            workstream_name: Name of existing workstream or new one if new=True
            new: If True, create new workstream; otherwise use existing
            cwd: Working directory (defaults to os.getcwd())
            lease_owner: Lease owner identifier (must not start with 'hook-attach:')
            
        Returns:
            Prepared run data including run_id and workstream info
            
        Raises:
            OwnershipConflictError: If workstream is busy or conflict exists
            OwnershipError: For other errors
        """
        if cwd is None:
            cwd = os.getcwd()
        
        if not cwd.strip():
            raise OwnershipError("cwd cannot be empty")
        
        if lease_owner is None:
            lease_owner = f"agent-{self.agent}:{uuid4().hex}"
        
        if lease_owner.lower().startswith("hook-attach:"):
            raise OwnershipError("lease_owner prefix 'hook-attach:' is reserved")
        
        repo_fingerprint = _compute_repo_fingerprint(cwd)
        worktree_fingerprint = _compute_worktree_fingerprint(cwd)
        
        body: dict[str, Any] = {
            "workspace": self.workspace,
            "project": self.project,
            "cwd": cwd,
            "repo_fingerprint": repo_fingerprint,
            "worktree_fingerprint": worktree_fingerprint,
            "lease_owner": lease_owner,
            "agent": self.harness_kind,
        }
        
        if workstream_name:
            if new:
                body["new_workstream"] = workstream_name
            else:
                body["workstream"] = workstream_name
        
        result = self._make_request("POST", "/workstream/runs", body)
        run_id = result.get("run_id")
        if run_id:
            self._run_cwds[str(run_id)] = cwd
        return result

    def get_run(self, run_id: str) -> dict[str, Any]:
        """Get current state of a managed run.
        
        Args:
            run_id: The run identifier
            
        Returns:
            Run state data
            
        Raises:
            OwnershipLostError: If run not found (404)
            OwnershipError: For other errors
        """
        return self._make_request("GET", f"/workstream/runs/{run_id}")

    def heartbeat(self, run_id: str) -> None:
        """Send heartbeat to maintain run ownership.
        
        Args:
            run_id: The run identifier
            
        Raises:
            OwnershipLostError: If ownership lost (403/404/409)
            OwnershipError: For other errors
        """
        try:
            self._make_request("POST", f"/workstream/runs/{run_id}/heartbeat")
        except OwnershipConflictError as exc:
            raise OwnershipLostError(f"Ownership lost during heartbeat: {exc}") from exc


    def _build_checkpoint(self, run_id: str | None = None) -> dict[str, Any]:
        # Bind the checkpoint to the worktree recorded at prepare_run time, not
        # the caller's process directory.
        cwd = self._run_cwds.get(run_id) if run_id else None
        head, branch = None, None
        try:
            r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5, cwd=cwd)
            if r.returncode == 0:
                head = r.stdout.strip()
            r = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True, timeout=5, cwd=cwd)
            if r.returncode == 0:
                branch = r.stdout.strip() or None
        except Exception:
            pass
        return {"head": head, "branch": branch, "changed_paths": []}

    def finish_run(
        self,
        run_id: str,
        events: list | None = None,
        exit_code: int = 0,
    ) -> dict[str, Any]:
        """Finish a managed run and optionally submit events.
        
        Args:
            run_id: The run identifier
            events: List of events to submit (optional)
            exit_code: Exit code for the run
            
        Returns:
            Finish result data
            
        Raises:
            OwnershipConflictError: If conflict exists
            OwnershipError: For other errors
        """
        body = {
            "events": events or [],
            "complete": True,
            "exit_code": exit_code,
            "checkpoint": self._build_checkpoint(run_id),
            "losses": [],
        }
        return self._make_request("POST", f"/workstream/runs/{run_id}/finish", body)

    def recover_finish(
        self,
        run_id: str,
        events: list | None = None,
    ) -> dict[str, Any]:
        """Recover and finish a managed run (idempotent).
        
        Args:
            run_id: The run identifier
            events: List of events to submit (optional)
            
        Returns:
            Recovery finish result data
            
        Raises:
            OwnershipConflictError: If conflict exists
            OwnershipError: For other errors
        """
        body = {
            "events": events or [],
            "complete": True,
            "checkpoint": self._build_checkpoint(run_id),
            "losses": [],
        }
        return self._make_request("POST", f"/workstream/runs/{run_id}/recover/finish", body)