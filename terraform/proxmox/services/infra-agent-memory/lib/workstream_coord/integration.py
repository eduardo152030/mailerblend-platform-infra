"""Pre-PR synchronization and semantic regression detection for workstream coordination."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from typing import Any, Optional


class IntegrationError(Exception):
    """Base class for integration analysis errors."""


@dataclass(frozen=True)
class Finding:
    """A single semantic regression finding."""

    file_path: str
    line_number: int
    content: str
    source: str  # "merged_tree" | "candidate_tree"
    classification: str  # "ACCIDENTAL_REMOVAL_SUSPECTED" | "INTENTIONAL_DELETION_REVIEW_REQUIRED"


@dataclass(frozen=True)
class IntegrationReport:
    """Result of analyzing a candidate branch for integration readiness."""

    target_sha: str
    head_sha: str
    base_sha: str
    merged_tree_sha: Optional[str]
    status: str  # "CLEAN" | "TEXTUAL_CONFLICT" | "BLOCK_SEMANTIC_REGRESSION" | "INTENTIONAL_DELETION_REVIEW_REQUIRED"
    removed_lines: list[dict[str, Any]] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""
        return {
            "target_sha": self.target_sha,
            "head_sha": self.head_sha,
            "base_sha": self.base_sha,
            "merged_tree_sha": self.merged_tree_sha,
            "status": self.status,
            "removed_lines": self.removed_lines,
            "findings": [asdict(f) for f in self.findings],
        }

    def to_json(self) -> str:
        """Return a JSON string representation."""
        return json.dumps(self.to_dict(), indent=2)


def _run_git(args: list[str], cwd: str, check: bool = True) -> subprocess.CompletedProcess:
    """Run a git command and return the result."""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    if check and result.returncode != 0:
        raise IntegrationError(f"git {' '.join(args)} failed: {result.stderr}")
    return result


def _stripped_lines(text: str) -> set[str]:
    """Return non-blank stripped lines from text, or empty set for binary content."""
    if "\x00" in text:
        return set()
    return {line.strip() for line in text.splitlines() if line.strip()}


def _blob_lines(rev: str, path: str, cwd: str) -> Optional[set[str]]:
    """Return stripped lines of a file at rev, or None if absent/binary."""
    result = _run_git(["show", f"{rev}:{path}"], cwd=cwd, check=False)
    if result.returncode != 0:
        return None
    return _stripped_lines(result.stdout)


def analyze_candidate(
    repo_path: str,
    head_sha: str,
    target_ref: str = "origin/main",
    fetch: bool = False,
) -> IntegrationReport:
    """
    Analyze a candidate branch for integration readiness.

    Args:
        repo_path: Path to the repository (primary checkout or any worktree).
        head_sha: The candidate commit SHA to analyze.
        target_ref: The target branch reference (default: origin/main).
        fetch: If True, run git fetch before analysis.

    Returns:
        IntegrationReport with status and findings.

    Raises:
        IntegrationError: If git operations fail.
    """
    if fetch:
        _run_git(["fetch", "origin"], cwd=repo_path)

    # Resolve SHAs
    target_result = _run_git(["rev-parse", target_ref], cwd=repo_path)
    target_sha = target_result.stdout.strip()

    head_result = _run_git(["rev-parse", head_sha], cwd=repo_path)
    head_sha_resolved = head_result.stdout.strip()

    base_result = _run_git(["merge-base", target_sha, head_sha_resolved], cwd=repo_path)
    base_sha = base_result.stdout.strip()

    # Simulate merge in temporary worktree
    with tempfile.TemporaryDirectory() as tmpdir:
        worktree_path = os.path.join(tmpdir, "merge-sim")
        _run_git(["worktree", "add", "--detach", worktree_path, head_sha_resolved], cwd=repo_path)

        try:
            merge_result = _run_git(
                ["merge", "--no-commit", "--no-ff", target_sha],
                cwd=worktree_path,
                check=False,
            )

            if merge_result.returncode != 0:
                conflicted_result = _run_git(
                    ["diff", "--name-only", "--diff-filter=U"],
                    cwd=worktree_path,
                )
                conflicted_files = [f for f in conflicted_result.stdout.strip().splitlines() if f]
                _run_git(["merge", "--abort"], cwd=worktree_path, check=False)

                return IntegrationReport(
                    target_sha=target_sha,
                    head_sha=head_sha_resolved,
                    base_sha=base_sha,
                    merged_tree_sha=None,
                    status="TEXTUAL_CONFLICT",
                    removed_lines=[],
                    findings=[
                        Finding(
                            file_path=f,
                            line_number=0,
                            content="",
                            source="merged_tree",
                            classification="ACCIDENTAL_REMOVAL_SUSPECTED",
                        )
                        for f in conflicted_files
                    ],
                )

            write_tree_result = _run_git(["write-tree"], cwd=worktree_path)
            merged_tree_sha = write_tree_result.stdout.strip()

        finally:
            _run_git(["worktree", "remove", "--force", worktree_path], cwd=repo_path, check=False)

    # --- Single-pass semantic classification ---
    findings: list[Finding] = []
    removed_lines: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()  # (file, content.strip(), classification)

    def _add_finding(file_path: str, content: str, source: str, classification: str) -> None:
        key = (file_path, content.strip(), classification)
        if key in seen:
            return
        seen.add(key)
        findings.append(
            Finding(
                file_path=file_path,
                line_number=0,
                content=content,
                source=source,
                classification=classification,
            )
        )
        if classification == "ACCIDENTAL_REMOVAL_SUSPECTED":
            removed_lines.append(
                {"file": file_path, "line": 0, "content": content, "source": source}
            )

    # Collect files changed on main (base..target) and their added lines
    main_diff_result = _run_git(["diff", "--name-only", base_sha, target_sha], cwd=repo_path)
    main_changed_files = [f for f in main_diff_result.stdout.strip().splitlines() if f]

    added_on_main: dict[str, set[str]] = {}
    for file_path in main_changed_files:
        diff_result = _run_git(
            ["diff", "--unified=0", base_sha, target_sha, "--", file_path], cwd=repo_path
        )
        lines: set[str] = set()
        for line in diff_result.stdout.splitlines():
            if line.startswith("+") and not line.startswith("+++"):
                content = line[1:]
                if content.strip():
                    lines.add(content.strip())
        if lines:
            added_on_main[file_path] = lines

    # Collect files changed on PR side (base..head) and their deleted lines
    pr_diff_result = _run_git(["diff", "--name-status", base_sha, head_sha_resolved], cwd=repo_path)
    pr_changed_files: dict[str, str] = {}
    for line in pr_diff_result.stdout.strip().splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0]
        file_path = parts[1] if len(parts) > 1 else ""
        pr_changed_files[file_path] = status

    pr_deleted_lines: dict[str, set[str]] = {}
    for file_path in pr_changed_files:
        diff_result = _run_git(
            ["diff", "--unified=0", base_sha, head_sha_resolved, "--", file_path], cwd=repo_path
        )
        lines: set[str] = set()
        for line in diff_result.stdout.splitlines():
            if line.startswith("-") and not line.startswith("---"):
                content = line[1:]
                if content.strip():
                    lines.add(content.strip())
        if lines:
            pr_deleted_lines[file_path] = lines

    # --- Merged tree check ---
    if merged_tree_sha:
        for file_path, main_added in added_on_main.items():
            merged_lines = _blob_lines(merged_tree_sha, file_path, repo_path)
            head_lines = _blob_lines(head_sha_resolved, file_path, repo_path)
            base_lines = _blob_lines(base_sha, file_path, repo_path) or set()

            for content in main_added:
                # Check merged tree first
                if merged_lines is not None and content in merged_lines:
                    # Line preserved in merge — but check if candidate's direct tree
                    # would silently revert it (stale-tree scenario). Only flag when
                    # the file exists at head AND the PR did NOT modify this file
                    # relative to base (if PR modified it, trust the merge simulation).
                    pr_touched_file = file_path in pr_changed_files
                    if not pr_touched_file and head_lines is not None and content not in head_lines:
                        if content in pr_deleted_lines.get(file_path, set()) and content in base_lines:
                            _add_finding(file_path, content, "merged_tree", "INTENTIONAL_DELETION_REVIEW_REQUIRED")
                        else:
                            _add_finding(file_path, content, "merged_tree", "ACCIDENTAL_REMOVAL_SUSPECTED")
                else:
                    # Line missing from merged tree (or file absent in merge)
                    if content in pr_deleted_lines.get(file_path, set()) and content in base_lines:
                        _add_finding(file_path, content, "merged_tree", "INTENTIONAL_DELETION_REVIEW_REQUIRED")
                    else:
                        _add_finding(file_path, content, "merged_tree", "ACCIDENTAL_REMOVAL_SUSPECTED")

    # --- Direct candidate tree check (whole-file deletions only) ---
    for file_path in pr_changed_files:
        if pr_changed_files[file_path].startswith("D"):
            # File deleted by PR — check if it existed at base or was modified on main
            base_lines = _blob_lines(base_sha, file_path, repo_path)
            head_lines = _blob_lines(head_sha_resolved, file_path, repo_path)
            if head_lines is None:  # confirmed absent at head
                if file_path in added_on_main or (base_lines is not None and base_lines):
                    if file_path in pr_deleted_lines:
                        _add_finding(file_path, "(whole file)", "candidate_tree", "INTENTIONAL_DELETION_REVIEW_REQUIRED")
                    else:
                        _add_finding(file_path, "(whole file)", "candidate_tree", "ACCIDENTAL_REMOVAL_SUSPECTED")

    # --- Candidate merge-history scan (follow-up commit after takeover) ---
    # Only consider merges that are NOT ancestors of base_sha (i.e., merges after branch point)
    merges_result = _run_git(
        ["rev-list", "--merges", f"{target_sha}..{head_sha_resolved}"],
        cwd=repo_path,
        check=False,
    )
    if merges_result.returncode == 0:
        for merge_sha in merges_result.stdout.strip().splitlines():
            if not merge_sha:
                continue

            # Skip merges that are ancestors of base (already-integrated history)
            is_ancestor_of_base = _run_git(
                ["merge-base", "--is-ancestor", merge_sha, base_sha], cwd=repo_path, check=False
            )
            if is_ancestor_of_base.returncode == 0:
                continue

            # Get parents of this merge
            parents_result = _run_git(
                ["rev-list", "--parents", "-n", "1", merge_sha], cwd=repo_path, check=False
            )
            if parents_result.returncode != 0:
                continue
            parts = parents_result.stdout.strip().split()
            if len(parts) < 3:
                continue  # not a merge commit
            m1, m2 = parts[1], parts[2]

            # Check if M^2 is an ancestor of (or equal to) target_sha
            is_ancestor = _run_git(
                ["merge-base", "--is-ancestor", m2, target_sha], cwd=repo_path, check=False
            )
            if is_ancestor.returncode != 0:
                continue

            # Compute merge-base of M^1 and M^2
            mb_result = _run_git(["merge-base", m1, m2], cwd=repo_path, check=False)
            if mb_result.returncode != 0:
                continue
            mb_sha = mb_result.stdout.strip()

            # Lines added on main between mb and M^2
            diff_result = _run_git(["diff", "--name-only", mb_sha, m2], cwd=repo_path)
            for file_path in diff_result.stdout.strip().splitlines():
                if not file_path:
                    continue
                file_diff = _run_git(
                    ["diff", "--unified=0", mb_sha, m2, "--", file_path], cwd=repo_path
                )
                main_added_here: set[str] = set()
                for line in file_diff.stdout.splitlines():
                    if line.startswith("+") and not line.startswith("+++"):
                        content = line[1:]
                        if content.strip():
                            main_added_here.add(content.strip())

                if not main_added_here:
                    continue

                # Filter: only check lines that are also in base..target (current PR delta)
                # OR, if base==target (no delta), check all lines from the merge itself
                if added_on_main.get(file_path):
                    relevant_lines = main_added_here & added_on_main[file_path]
                else:
                    # base==target scenario: use all lines added in this merge
                    relevant_lines = main_added_here
                if not relevant_lines:
                    continue

                # Check if these lines are missing from M and still missing from head
                m_lines = _blob_lines(merge_sha, file_path, repo_path) or set()
                head_lines = _blob_lines(head_sha_resolved, file_path, repo_path) or set()
                m1_lines = _blob_lines(m1, file_path, repo_path) or set()

                for content in relevant_lines:
                    if content not in m_lines and content not in head_lines:
                        # Check if line existed in M^1 (pre-existing) or was added on main
                        if content in m1_lines:
                            _add_finding(file_path, content, "candidate_tree", "INTENTIONAL_DELETION_REVIEW_REQUIRED")
                        else:
                            # Line was added on main between mb and M^2, but dropped in merge resolution
                            # This is a takeover scenario — classify as ACCIDENTAL to block
                            _add_finding(file_path, content, "candidate_tree", "ACCIDENTAL_REMOVAL_SUSPECTED")

    # --- Ordinary intentional deletions (PR deleted pre-existing lines) ---
    for file_path in pr_changed_files:
        if pr_changed_files[file_path].startswith("D"):
            continue  # whole-file deletions handled above
        deleted = pr_deleted_lines.get(file_path, set())
        if not deleted:
            continue

        # Collect added lines to detect modifications (deleted+added pairs)
        file_diff = _run_git(
            ["diff", "--unified=0", base_sha, head_sha_resolved, "--", file_path], cwd=repo_path
        )
        added_lines: set[str] = set()
        for line in file_diff.stdout.splitlines():
            if line.startswith("+") and not line.startswith("+++"):
                content = line[1:]
                if content.strip():
                    added_lines.add(content.strip())

        head_lines = _blob_lines(head_sha_resolved, file_path, repo_path) or set()
        base_lines = _blob_lines(base_sha, file_path, repo_path) or set()

        for content in deleted:
            # Skip lines that were added on main (base..target) — those are handled by merge-history scan
            if content in added_on_main.get(file_path, set()):
                continue
            if content not in base_lines:
                continue  # not pre-existing at base
            if content in head_lines:
                continue  # still present (indentation-only reformatting)
            # Skip if this looks like a modification (line was changed, not deleted)
            # Heuristic: if there are added lines and the file was modified, skip individual line deletions
            if pr_changed_files[file_path] == "M" and added_lines:
                continue  # modifications handled by merge simulation, not flagged as deletions
            _add_finding(file_path, content, "candidate_tree", "INTENTIONAL_DELETION_REVIEW_REQUIRED")

    # Determine final status
    has_accidental = any(f.classification == "ACCIDENTAL_REMOVAL_SUSPECTED" for f in findings)
    has_intentional = any(f.classification == "INTENTIONAL_DELETION_REVIEW_REQUIRED" for f in findings)

    if has_accidental:
        status = "BLOCK_SEMANTIC_REGRESSION"
    elif has_intentional:
        status = "INTENTIONAL_DELETION_REVIEW_REQUIRED"
    else:
        status = "CLEAN"

    return IntegrationReport(
        target_sha=target_sha,
        head_sha=head_sha_resolved,
        base_sha=base_sha,
        merged_tree_sha=merged_tree_sha,
        status=status,
        removed_lines=removed_lines,
        findings=findings,
    )


def revalidate_report(
    report: IntegrationReport,
    current_target_sha: str,
    current_head_sha: str,
) -> bool:
    """
    Check if a report is still valid given current SHAs.

    Args:
        report: The IntegrationReport to validate.
        current_target_sha: Current target branch SHA.
        current_head_sha: Current candidate HEAD SHA.

    Returns:
        True if the report is still valid, False if stale/invalidated.
    """
    return report.target_sha == current_target_sha and report.head_sha == current_head_sha