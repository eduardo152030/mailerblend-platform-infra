"""Git worktree lifecycle coordination wrapper for workstream isolation."""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .scope import ActiveScope, ScopeDecision, ScopeOutcome, check_scope_overlap


class WorktreeError(Exception):
    """Base class for worktree lifecycle errors."""


class BranchNamingError(WorktreeError):
    """Raised when branch name does not follow <type>/<slug> convention."""


class PrimaryCheckoutError(WorktreeError):
    """Raised when attempting to use primary checkout as a write target."""


class BranchExistsError(WorktreeError):
    """Raised when target branch already exists and reuse is not allowed."""


@dataclass(frozen=True)
class RepoInfo:
    """Repository identity and state information."""

    repo_root: str
    git_common_dir: str
    current_branch: Optional[str]
    head_sha: str
    dirty_files: list[str] = field(default_factory=list)
    untracked_files: list[str] = field(default_factory=list)
    worktrees: list[dict[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class WorktreeValidation:
    """Result of validating a new worktree creation."""

    allowed: bool
    outcome: ScopeOutcome
    base_sha: Optional[str] = None
    scope_decision: Optional[ScopeDecision] = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _run_git(args: list[str], cwd: str, check: bool = True) -> subprocess.CompletedProcess:
    """Run a git command and return the result."""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if check and result.returncode != 0:
        raise WorktreeError(f"git {' '.join(args)} failed: {result.stderr}")
    return result


def inspect_repo(repo_path: str) -> RepoInfo:
    """
    Inspect repository identity and state.

    Args:
        repo_path: Path to any location inside the repository.

    Returns:
        RepoInfo with repository root, common dir, branch, HEAD, dirty/untracked files,
        and existing worktrees.
    """
    # Resolve repository root
    result = _run_git(["rev-parse", "--show-toplevel"], cwd=repo_path)
    repo_root = result.stdout.strip()

    # Resolve git common directory (shared across worktrees)
    result = _run_git(["rev-parse", "--git-common-dir"], cwd=repo_path)
    git_common_dir = result.stdout.strip()
    if not os.path.isabs(git_common_dir):
        git_common_dir = os.path.join(repo_root, git_common_dir)

    # Get current branch (may be None for detached HEAD)
    result = _run_git(["branch", "--show-current"], cwd=repo_path)
    current_branch = result.stdout.strip() or None

    # Get HEAD SHA
    result = _run_git(["rev-parse", "HEAD"], cwd=repo_path)
    head_sha = result.stdout.strip()

    # Get dirty and untracked files
    result = _run_git(["status", "--porcelain"], cwd=repo_path)
    dirty_files: list[str] = []
    untracked_files: list[str] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        status_code = line[:2]
        file_path = line[3:]
        if "M" in status_code or "A" in status_code or "D" in status_code:
            dirty_files.append(file_path)
        elif "??" in status_code:
            untracked_files.append(file_path)

    # List existing worktrees
    result = _run_git(["worktree", "list", "--porcelain"], cwd=repo_path)
    worktrees: list[dict[str, str]] = []
    current_worktree: dict[str, str] = {}
    for line in result.stdout.splitlines():
        if line.startswith("worktree "):
            if current_worktree:
                worktrees.append(current_worktree)
            current_worktree = {"path": line[9:]}
        elif line.startswith("HEAD "):
            current_worktree["head"] = line[5:]
        elif line.startswith("branch "):
            branch_ref = line[7:]
            if branch_ref.startswith("refs/heads/"):
                current_worktree["branch"] = branch_ref[11:]
            else:
                current_worktree["branch"] = branch_ref
        elif line == "detached":
            current_worktree["detached"] = "true"
        elif line.startswith("bare"):
            current_worktree["bare"] = "true"
    if current_worktree:
        worktrees.append(current_worktree)

    return RepoInfo(
        repo_root=repo_root,
        git_common_dir=git_common_dir,
        current_branch=current_branch,
        head_sha=head_sha,
        dirty_files=dirty_files,
        untracked_files=untracked_files,
        worktrees=worktrees,
    )


def _validate_branch_name(branch: str) -> None:
    """Validate branch name follows <type>/<slug> convention."""
    if not re.match(r"^[a-z0-9]+/[a-z0-9._-]+$", branch):
        raise BranchNamingError(
            f"Branch {branch!r} does not follow <type>/<slug> convention "
            "(e.g., feat/my-feature, fix/bug-123)"
        )


def _branch_exists(repo_path: str, branch: str) -> bool:
    """Check if a branch exists in the repository."""
    result = _run_git(["rev-parse", "--verify", f"refs/heads/{branch}"], cwd=repo_path, check=False)
    return result.returncode == 0


def validate_new_worktree(
    repo_path: str,
    branch: str,
    base_ref: str = "origin/main",
    declared_scope: Optional[list[str]] = None,
    active_workstreams: Optional[list[ActiveScope]] = None,
    fetch: bool = False,
    allow_existing_branch: bool = False,
    exclusive: bool = False,
) -> WorktreeValidation:
    """
    Validate whether a new worktree can be created safely.

    Args:
        repo_path: Path to the repository (primary checkout or any worktree).
        branch: Target branch name for the new worktree.
        base_ref: Base reference to create the branch from (default: origin/main).
        declared_scope: List of file paths this workstream will modify.
        active_workstreams: List of currently active workstream scopes.
        fetch: If True, run git fetch origin main before validation.
        allow_existing_branch: If True, allow reusing an existing branch.

    Returns:
        WorktreeValidation with allowed status, outcome, base SHA, and any errors/warnings.

    Raises:
        BranchNamingError: If branch name is invalid.
        PrimaryCheckoutError: If repo_path is the primary checkout (write target).
        BranchExistsError: If branch exists and allow_existing_branch is False.
    """
    errors: list[str] = []
    warnings: list[str] = []

    # Validate branch naming convention
    try:
        _validate_branch_name(branch)
    except BranchNamingError as e:
        return WorktreeValidation(allowed=False, outcome=ScopeOutcome.ALLOW, errors=[str(e)])

    # Inspect repository state
    repo_info = inspect_repo(repo_path)

    # Rule 03: never operate from the primary checkout (including subdirectories)
    primary_worktree = repo_info.worktrees[0] if repo_info.worktrees else None
    if primary_worktree and os.path.realpath(primary_worktree["path"]) == os.path.realpath(repo_info.repo_root):
        return WorktreeValidation(
            allowed=False,
            outcome=ScopeOutcome.ALLOW,
            errors=["Cannot use primary checkout as a write target; run from a dedicated worktree."],
        )

    # Check if branch already exists
    if _branch_exists(repo_path, branch):
        if not allow_existing_branch:
            return WorktreeValidation(
                allowed=False,
                outcome=ScopeOutcome.ALLOW,
                errors=[f"Branch {branch!r} already exists. Use allow_existing_branch=True to reuse it."],
            )
        else:
            warnings.append(f"Reusing existing branch {branch!r}.")

    # Fetch if requested
    if fetch:
        result = _run_git(["fetch", "origin", "main"], cwd=repo_path, check=False)
        if result.returncode != 0:
            return WorktreeValidation(
                allowed=False,
                outcome=ScopeOutcome.ALLOW,
                errors=[f"git fetch failed: {result.stderr}"],
            )

    # Resolve base SHA
    result = _run_git(["rev-parse", base_ref], cwd=repo_path, check=False)
    if result.returncode != 0:
        return WorktreeValidation(
            allowed=False,
            outcome=ScopeOutcome.ALLOW,
            errors=[f"Cannot resolve base ref {base_ref!r}: {result.stderr}"],
        )
    base_sha = result.stdout.strip()

    # Report dirty/untracked files in source checkout (warning only)
    if repo_info.dirty_files:
        warnings.append(f"Source checkout has {len(repo_info.dirty_files)} dirty file(s).")
    if repo_info.untracked_files:
        warnings.append(f"Source checkout has {len(repo_info.untracked_files)} untracked file(s).")

    # Evaluate scope overlap if declared_scope and active_workstreams provided
    scope_decision = None
    outcome = ScopeOutcome.ALLOW
    if declared_scope is not None and active_workstreams is not None:
        scope_decision = check_scope_overlap(declared_scope, active_workstreams, exclusive=exclusive)
        outcome = scope_decision.outcome

        if outcome == ScopeOutcome.BLOCK_DUPLICATE_EXCLUSIVE:
            errors.append(f"Scope overlap with exclusive workstream: {scope_decision.actionable_hint}")
        elif outcome == ScopeOutcome.COORDINATE_REQUIRED:
            warnings.append(f"Scope overlap detected: {scope_decision.actionable_hint}")

    allowed = len(errors) == 0

    return WorktreeValidation(
        allowed=allowed,
        outcome=outcome,
        base_sha=base_sha if allowed else None,
        scope_decision=scope_decision,
        errors=errors,
        warnings=warnings,
    )


def create_worktree(
    repo_path: str,
    branch: str,
    target_dir: str,
    base_ref: str = "origin/main",
    declared_scope: Optional[list[str]] = None,
    active_workstreams: Optional[list[ActiveScope]] = None,
    fetch: bool = False,
    allow_existing_branch: bool = False,
    acknowledge_coordinate_required: bool = False,
    exclusive: bool = False,
    store=None,
    reservation_key: Optional[str] = None,
    owner_agent: Optional[str] = None,
    generation: Optional[int] = None,
) -> WorktreeValidation:
    """
    Create a new worktree after validation.

    Args:
        repo_path: Path to the repository (primary checkout or any worktree).
        branch: Target branch name for the new worktree.
        target_dir: Absolute path where the new worktree should be created.
        base_ref: Base reference to create the branch from (default: origin/main).
        declared_scope: List of file paths this workstream will modify.
        active_workstreams: List of currently active workstream scopes.
        fetch: If True, run git fetch origin main before validation.
        allow_existing_branch: If True, allow reusing an existing branch.
        acknowledge_coordinate_required: If True, proceed even if COORDINATE_REQUIRED.
        store: Optional ReservationStore for fenced mutation execution.
        reservation_key: Resource key identifying the reservation to verify.
        owner_agent: Agent identity that must own the reservation.
        generation: Exact generation that must match (prevents stale-owner writes).

    Returns:
        WorktreeValidation with allowed status and base SHA on success.

    Raises:
        WorktreeError: If worktree creation fails.
        StaleGenerationError: If store is provided and the generation does not match.
    """
    # Validate first
    validation = validate_new_worktree(
        repo_path=repo_path,
        branch=branch,
        base_ref=base_ref,
        declared_scope=declared_scope,
        active_workstreams=active_workstreams,
        fetch=fetch,
        allow_existing_branch=allow_existing_branch,
        exclusive=exclusive,
    )

    if not validation.allowed:
        return validation

    # Check if COORDINATE_REQUIRED and not acknowledged
    if validation.outcome == ScopeOutcome.COORDINATE_REQUIRED and not acknowledge_coordinate_required:
        return WorktreeValidation(
            allowed=False,
            outcome=validation.outcome,
            scope_decision=validation.scope_decision,
            errors=["COORDINATE_REQUIRED outcome; set acknowledge_coordinate_required=True to proceed."],
            warnings=validation.warnings,
        )

    # Ensure target directory is outside the primary checkout
    repo_info = inspect_repo(repo_path)
    primary_worktree = repo_info.worktrees[0] if repo_info.worktrees else None
    if primary_worktree:
        primary_path = os.path.realpath(primary_worktree["path"])
        target_real = os.path.realpath(target_dir)
        # Check if target is inside the primary checkout directory
        try:
            rel = os.path.relpath(target_real, primary_path)
            if not rel.startswith(".."):
                return WorktreeValidation(
                    allowed=False,
                    outcome=validation.outcome,
                    errors=[f"Target directory {target_dir!r} is inside the primary checkout."],
                    warnings=validation.warnings,
                )
        except ValueError:
            # On Windows, different drives; on Unix this shouldn't happen
            pass

    # Create the worktree
    if validation.base_sha is None:
        raise WorktreeError("Validation succeeded but base_sha is None")

    def _do_create() -> WorktreeValidation:
        result = _run_git(
            ["worktree", "add", "-b", branch, target_dir, validation.base_sha],
            cwd=repo_path,
            check=False,
        )
        if result.returncode != 0:
            return WorktreeValidation(
                allowed=False,
                outcome=validation.outcome,
                errors=[f"git worktree add failed: {result.stderr}"],
                warnings=validation.warnings,
            )

        # Record metadata (base SHA + worktree path) in a compact JSON file
        metadata_dir = os.path.join(repo_info.git_common_dir, "workstream-coord")
        os.makedirs(metadata_dir, exist_ok=True)
        metadata_path = os.path.join(metadata_dir, f"{branch.replace('/', '_')}.json")
        metadata = {
            "branch": branch,
            "base_sha": validation.base_sha,
            "worktree_path": os.path.abspath(target_dir),
            "created_at": __import__("time").time(),
        }
        with open(metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)

        return WorktreeValidation(
            allowed=True,
            outcome=validation.outcome,
            base_sha=validation.base_sha,
            scope_decision=validation.scope_decision,
            warnings=validation.warnings,
        )

    if store is not None and reservation_key is not None and owner_agent is not None and generation is not None:
        return store.run_guarded(reservation_key, owner_agent, generation, _do_create)

    # Standalone advisory mode: no fencing reservation provided.
    warnings = list(validation.warnings)
    warnings.append(
        "Worktree mutation ran without a fencing reservation; "
        "pass store/reservation_key/owner_agent/generation for atomic protection."
    )
    result = _do_create()
    if result.allowed:
        result.warnings.extend(warnings)
    return result