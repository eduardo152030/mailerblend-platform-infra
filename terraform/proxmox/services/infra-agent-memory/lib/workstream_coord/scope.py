"""Deterministic file scope normalization and overlap detection for workstream coordination."""

from __future__ import annotations

import os
import posixpath
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class ScopeOutcome(str, Enum):
    """Possible outcomes of scope overlap checking."""

    ALLOW = "ALLOW"
    COORDINATE_REQUIRED = "COORDINATE_REQUIRED"
    BLOCK_DUPLICATE_EXCLUSIVE = "BLOCK_DUPLICATE_EXCLUSIVE"


@dataclass(frozen=True)
class ActiveScope:
    """Represents an active workstream's file scope declaration."""

    workstream_id: str
    paths: list[str]
    exclusive: bool
    shared_components: list[str]
    owner_agent: str


@dataclass(frozen=True)
class ScopeConflict:
    """A single conflict detected during overlap checking."""

    kind: Literal["file_overlap", "directory_overlap", "shared_component", "pr_concurrent"]
    candidate_path: str
    conflicting_path_or_pr: str
    workstream_id: str
    owner_agent: str


@dataclass(frozen=True)
class ScopeDecision:
    """Result of scope overlap checking."""

    outcome: ScopeOutcome
    conflicts: list[ScopeConflict] = field(default_factory=list)
    actionable_hint: str | None = None


def normalize_scope(repo_root: str, raw_paths: list[str]) -> list[str]:
    """
    Convert absolute paths inside repo_root to normalized repo-relative POSIX paths.

    Args:
        repo_root: Absolute path to the repository root.
        raw_paths: List of absolute or relative paths to normalize.

    Returns:
        List of normalized repo-relative POSIX paths with trailing slashes stripped.

    Raises:
        ValueError: If any path escapes the repository root via '..' or symlinks.
    """
    repo_root_abs = os.path.realpath(repo_root)
    normalized: list[str] = []

    for raw_path in raw_paths:
        # Strip trailing slashes first to handle directory declarations cleanly
        cleaned = raw_path.rstrip("/")

        if not cleaned:
            continue

        # Convert to absolute path
        if os.path.isabs(cleaned):
            abs_path = os.path.realpath(cleaned)
        else:
            abs_path = os.path.realpath(os.path.join(repo_root_abs, cleaned))

        # Check if path is within repo root
        try:
            rel_path = os.path.relpath(abs_path, repo_root_abs)
        except ValueError:
            # On Windows, different drives; on Unix this shouldn't happen with realpath
            raise ValueError(f"Path {raw_path} is outside repository root")

        # Reject paths that escape via '..'
        if rel_path.startswith(".."):
            raise ValueError(f"Path {raw_path} escapes repository root")

        # Convert to POSIX path and normalize
        posix_rel = rel_path.replace(os.sep, "/")
        normalized_posix = posixpath.normpath(posix_rel)

        # Final check: ensure no '..' in normalized path
        if ".." in normalized_posix.split("/"):
            raise ValueError(f"Path {raw_path} contains invalid traversal after normalization")

        # Repository root normalizes to "." so it can act as an ancestor of every path.
        if normalized_posix == os.curdir:
            normalized_posix = "."

        normalized.append(normalized_posix)

    return normalized


def _paths_overlap(path_a: str, path_b: str) -> bool:
    """
    Check if two paths overlap (identical or one is nested under the other).

    Args:
        path_a: First normalized POSIX path.
        path_b: Second normalized POSIX path.

    Returns:
        True if paths are identical or one is a directory containing the other.
    """
    if path_a == path_b:
        return True

    # Repository root "." is an ancestor of every repo-relative path.
    if path_a == ".":
        return path_b != "" and not path_b.startswith("/")
    if path_b == ".":
        return path_a != "" and not path_a.startswith("/")

    # Check if path_a is a prefix of path_b (directory vs file)
    # e.g., "a/b" overlaps with "a/b/c.py"
    if path_b.startswith(path_a + "/"):
        return True

    # Check if path_b is a prefix of path_a
    if path_a.startswith(path_b + "/"):
        return True

    return False


def check_scope_overlap(
    candidate_paths: list[str],
    active_scopes: list[ActiveScope],
    pr_changed_files: list[str] | None = None,
    exclusive: bool = False,
) -> ScopeDecision:
    """
    Check if candidate paths overlap with any active scopes or concurrent PR changes.

    Args:
        candidate_paths: List of normalized repo-relative POSIX paths for the new workstream.
        active_scopes: List of currently active workstream scopes.
        pr_changed_files: Optional list of files changed in a concurrent PR.

    Returns:
        ScopeDecision with outcome, conflicts, and actionable hint if needed.
    """
    conflicts: list[ScopeConflict] = []
    has_exclusive_overlap = False
    has_coordinate_overlap = False

    # Check overlap with active scopes
    for scope in active_scopes:
        # Check file/directory overlaps
        for candidate_path in candidate_paths:
            for scope_path in scope.paths:
                if _paths_overlap(candidate_path, scope_path):
                    conflicts.append(
                        ScopeConflict(
                            kind="file_overlap" if candidate_path == scope_path else "directory_overlap",
                            candidate_path=candidate_path,
                            conflicting_path_or_pr=scope_path,
                            workstream_id=scope.workstream_id,
                            owner_agent=scope.owner_agent,
                        )
                    )

                    # Determine severity: block only if both candidate and active are exclusive
                    if exclusive and scope.exclusive:
                        has_exclusive_overlap = True
                    else:
                        has_coordinate_overlap = True

        # Check shared component overlaps
        for candidate_path in candidate_paths:
            for shared_comp in scope.shared_components:
                # Shared components are tags like "shared:roadmap". A conflict is
                # only flagged when the candidate path itself matches the component;
                # an active scope merely declaring the tag is not enough.
                comp_name = shared_comp.split(":")[-1] if ":" in shared_comp else shared_comp
                if comp_name in candidate_path:
                    conflicts.append(
                        ScopeConflict(
                            kind="shared_component",
                            candidate_path=candidate_path,
                            conflicting_path_or_pr=shared_comp,
                            workstream_id=scope.workstream_id,
                            owner_agent=scope.owner_agent,
                        )
                    )
                    has_coordinate_overlap = True

    # Check overlap with concurrent PR changed files
    if pr_changed_files:
        for candidate_path in candidate_paths:
            for pr_file in pr_changed_files:
                if _paths_overlap(candidate_path, pr_file):
                    conflicts.append(
                        ScopeConflict(
                            kind="pr_concurrent",
                            candidate_path=candidate_path,
                            conflicting_path_or_pr=pr_file,
                            workstream_id="concurrent_pr",
                            owner_agent="unknown",
                        )
                    )
                    has_coordinate_overlap = True

    # Determine outcome
    if has_exclusive_overlap:
        outcome = ScopeOutcome.BLOCK_DUPLICATE_EXCLUSIVE
        hint = "Drop exclusive flag or split scope to avoid duplicate exclusive workstreams."
    elif has_coordinate_overlap:
        outcome = ScopeOutcome.COORDINATE_REQUIRED
        if any(c.kind == "shared_component" for c in conflicts):
            hint = "Coordinate with owner agent(s) on shared component changes."
        elif any(c.kind == "pr_concurrent" for c in conflicts):
            hint = "Coordinate with concurrent PR author to avoid merge conflicts."
        else:
            hint = "Coordinate with owner agent(s) on overlapping file scope."
    else:
        outcome = ScopeOutcome.ALLOW
        hint = None

    return ScopeDecision(outcome=outcome, conflicts=conflicts, actionable_hint=hint)


def check_scope_extension(
    previous_paths: list[str],
    new_paths: list[str],
    active_scopes: list[ActiveScope],
    pr_changed_files: list[str] | None = None,
    exclusive: bool = False,
    self_workstream_id: str | None = None,
) -> ScopeDecision:
    """
    Check if extending a workstream's scope introduces new conflicts.

    Only evaluates newly added paths (new_paths - previous_paths).

    Args:
        previous_paths: Previously declared normalized paths for this workstream.
        new_paths: New proposed normalized paths (full set, not just additions).
        active_scopes: List of currently active workstream scopes.
        pr_changed_files: Optional list of files changed in a concurrent PR.

    Returns:
        ScopeDecision with outcome, conflicts, and actionable hint if needed.
    """
    # Find newly added paths
    previous_set = set(previous_paths)
    new_additions = [p for p in new_paths if p not in previous_set]

    if not new_additions:
        return ScopeDecision(outcome=ScopeOutcome.ALLOW, conflicts=[], actionable_hint=None)

    # Check overlap only for newly added paths, excluding our own workstream
    others = [s for s in active_scopes if s.workstream_id != self_workstream_id]
    return check_scope_overlap(new_additions, others, pr_changed_files, exclusive=exclusive)