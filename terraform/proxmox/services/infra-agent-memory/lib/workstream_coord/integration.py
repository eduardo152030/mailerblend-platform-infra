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

    # Check divergence
    rev_list_result = _run_git(
        ["rev-list", "--left-right", "--count", f"{target_sha}...{head_sha_resolved}"],
        cwd=repo_path,
    )
    counts = rev_list_result.stdout.strip().split()
    target_ahead = int(counts[0]) if len(counts) > 0 else 0
    head_ahead = int(counts[1]) if len(counts) > 1 else 0

    # Get changed files on PR side
    diff_result = _run_git(["diff", "--name-status", base_sha, head_sha_resolved], cwd=repo_path)
    pr_changed_files: dict[str, str] = {}
    for line in diff_result.stdout.strip().splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0]
        file_path = parts[1] if len(parts) > 1 else ""
        pr_changed_files[file_path] = status

    # Create temporary worktree for merge simulation
    with tempfile.TemporaryDirectory() as tmpdir:
        worktree_path = os.path.join(tmpdir, "merge-sim")
        _run_git(["worktree", "add", "--detach", worktree_path, head_sha_resolved], cwd=repo_path)

        try:
            # Attempt merge
            merge_result = _run_git(
                ["merge", "--no-commit", "--no-ff", target_sha],
                cwd=worktree_path,
                check=False,
            )

            if merge_result.returncode != 0:
                # Textual conflict detected
                conflicted_result = _run_git(
                    ["diff", "--name-only", "--diff-filter=U"],
                    cwd=worktree_path,
                )
                conflicted_files = [f for f in conflicted_result.stdout.strip().splitlines() if f]

                # Clean up merge state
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

            # Clean merge - get merged tree SHA
            write_tree_result = _run_git(["write-tree"], cwd=worktree_path)
            merged_tree_sha = write_tree_result.stdout.strip()

        finally:
            _run_git(["worktree", "remove", "--force", worktree_path], cwd=repo_path, check=False)

    # Semantic regression detection
    findings: list[Finding] = []
    removed_lines: list[dict[str, Any]] = []

    # Check for intentional deletions in the PR itself (files changed on PR side)
    # Only flag if the deleted line existed at base_sha (pre-existing) AND was not added by main
    for file_path, status in pr_changed_files.items():
        if status.startswith("D"):
            # File was deleted entirely - check if it had content that might be needed
            continue

        # Get lines deleted by the PR
        pr_deleted_result = _run_git(
            ["diff", "--unified=0", base_sha, head_sha_resolved, "--", file_path],
            cwd=repo_path,
        )

        for line in pr_deleted_result.stdout.splitlines():
            if line.startswith("-") and not line.startswith("---"):
                content = line[1:]
                if content.strip():  # Ignore blank lines
                    # Verify this line existed at base_sha (was pre-existing)
                    base_file_result = _run_git(
                        ["show", f"{base_sha}:{file_path}"],
                        cwd=repo_path,
                        check=False,
                    )
                    if base_file_result.returncode == 0 and content in base_file_result.stdout:
                        # Check if main added this line after base (would make it conflict-side takeover)
                        # When base==target, we can't use diff, so skip the intentional-deletion flag
                        # and let the conflict-side takeover check handle it
                        if base_sha != target_sha:
                            main_added_result = _run_git(
                                ["diff", "--unified=0", base_sha, target_sha, "--", file_path],
                                cwd=repo_path,
                            )
                            main_added_lines = set()
                            for mline in main_added_result.stdout.splitlines():
                                if mline.startswith("+") and not mline.startswith("+++"):
                                    mcontent = mline[1:]
                                    if mcontent.strip():
                                        main_added_lines.add(mcontent)

                            # Skip if main added this line (conflict-side takeover scenario)
                            if content in main_added_lines:
                                continue
                        else:
                            # base == target: skip lines introduced via a target-side merge parent
                            # so the takeover check below reports them once as accidental removals.
                            target_file_check = _run_git(
                                ["show", f"{target_sha}:{file_path}"], cwd=repo_path, check=False
                            )
                            if target_file_check.returncode == 0 and content in target_file_check.stdout:
                                continue

                        # Ignore indentation-only / whitespace reformatting of a line still present in the PR
                        cand_check = _run_git(
                            ["show", f"{head_sha_resolved}:{file_path}"], cwd=repo_path, check=False
                        )
                        if cand_check.returncode == 0 and content.strip() in {
                            l.strip() for l in cand_check.stdout.splitlines() if l.strip()
                        }:
                            continue

                        findings.append(
                            Finding(
                                file_path=file_path,
                                line_number=0,
                                content=content,
                                source="candidate_tree",
                                classification="INTENTIONAL_DELETION_REVIEW_REQUIRED",
                            )
                        )

    # Check for conflict-side takeover: when head already merged main (base==target),
    # find the original branch point and check what main added after that
    if base_sha == target_sha:
        # Find the first parent of head (the original branch before merge)
        first_parent_result = _run_git(
            ["rev-list", "--parents", "-n", "1", head_sha_resolved],
            cwd=repo_path,
            check=False,
        )
        
        # If head is a merge commit, get its first parent (the feature branch before merge)
        original_branch_point = None
        if first_parent_result.returncode == 0:
            parts = first_parent_result.stdout.strip().split()
            if len(parts) >= 3:  # Merge commits have multiple parents
                original_branch_point = parts[1]  # First parent is the feature branch
        
        # If we found an original branch point, use it to detect what main added
        check_base = original_branch_point if original_branch_point else base_sha
        
        # Only inspect files that actually differ between target and candidate
        target_files_result = _run_git(["diff", "--name-only", target_sha, head_sha_resolved], cwd=repo_path)
        target_files = [f for f in target_files_result.stdout.strip().splitlines() if f]
        
        for file_path in target_files:
            # Get content at target and candidate
            target_file_result = _run_git(
                ["show", f"{target_sha}:{file_path}"],
                cwd=repo_path,
                check=False,
            )
            candidate_file_result = _run_git(
                ["show", f"{head_sha_resolved}:{file_path}"],
                cwd=repo_path,
                check=False,
            )
            
            if target_file_result.returncode != 0 or candidate_file_result.returncode != 0:
                continue
            
            target_content = target_file_result.stdout
            candidate_content = candidate_file_result.stdout
            if "\x00" in target_content or "\x00" in candidate_content:
                continue  # skip binary assets (e.g. .drawio/.png)

            # Find lines in target that are missing from candidate
            target_lines = set(target_content.splitlines())
            candidate_lines = set(candidate_content.splitlines())
            missing_lines = target_lines - candidate_lines
            
            for content in missing_lines:
                if not content.strip():  # Ignore blank lines
                    continue
                
                # Check if this line existed at the original branch point (before merge)
                check_base_file_result = _run_git(
                    ["show", f"{check_base}:{file_path}"],
                    cwd=repo_path,
                    check=False,
                )
                existed_at_branch_point = (
                    check_base_file_result.returncode == 0 and content in check_base_file_result.stdout
                )
                
                if existed_at_branch_point:
                    # Line existed before merge - intentional deletion
                    findings.append(
                        Finding(
                            file_path=file_path,
                            line_number=0,
                            content=content,
                            source="candidate_tree",
                            classification="INTENTIONAL_DELETION_REVIEW_REQUIRED",
                        )
                    )
                else:
                    # Line was added by main after branch point - accidental removal (conflict-side takeover)
                    findings.append(
                        Finding(
                            file_path=file_path,
                            line_number=0,
                            content=content,
                            source="candidate_tree",
                            classification="ACCIDENTAL_REMOVAL_SUSPECTED",
                        )
                    )
                    removed_lines.append(
                        {
                            "file": file_path,
                            "line": 0,
                            "content": content,
                            "source": "candidate_tree",
                        }
                    )

    # Get files changed on main between base and target (for merged tree check)
    main_diff_result = _run_git(["diff", "--name-only", base_sha, target_sha], cwd=repo_path)
    main_changed_files = [f for f in main_diff_result.stdout.strip().splitlines() if f]

    for file_path in main_changed_files:
        # Get lines added on main
        main_added_result = _run_git(
            ["diff", "--unified=0", base_sha, target_sha, "--", file_path],
            cwd=repo_path,
        )

        added_lines: list[tuple[int, str]] = []
        current_line_num = 0
        for line in main_added_result.stdout.splitlines():
            if line.startswith("@@"):
                # Parse hunk header: @@ -old_start,old_count +new_start,new_count @@
                parts = line.split()
                if len(parts) >= 3:
                    new_range = parts[2]
                    if "+" in new_range:
                        start_str = new_range.split("+")[1].split(",")[0]
                        current_line_num = int(start_str)
            elif line.startswith("+") and not line.startswith("+++"):
                content = line[1:]
                if content.strip():  # Ignore blank lines
                    added_lines.append((current_line_num, content))
                    current_line_num += 1

        if not added_lines:
            continue

        # Check if PR deleted these lines intentionally
        pr_deleted_result = _run_git(
            ["diff", "--unified=0", base_sha, head_sha_resolved, "--", file_path],
            cwd=repo_path,
        )

        pr_deleted_lines: set[str] = set()
        for line in pr_deleted_result.stdout.splitlines():
            if line.startswith("-") and not line.startswith("---"):
                content = line[1:]
                if content.strip():
                    pr_deleted_lines.add(content)

        # Check merged tree result
        if merged_tree_sha:
            merged_file_result = _run_git(
                ["show", f"{merged_tree_sha}:{file_path}"],
                cwd=repo_path,
                check=False,
            )
            if merged_file_result.returncode == 0:
                merged_content = merged_file_result.stdout
                for line_num, content in added_lines:
                    if content not in merged_content:
                        # Check if PR intentionally deleted it
                        if content in pr_deleted_lines:
                            findings.append(
                                Finding(
                                    file_path=file_path,
                                    line_number=line_num,
                                    content=content,
                                    source="merged_tree",
                                    classification="INTENTIONAL_DELETION_REVIEW_REQUIRED",
                                )
                            )
                        else:
                            findings.append(
                                Finding(
                                    file_path=file_path,
                                    line_number=line_num,
                                    content=content,
                                    source="merged_tree",
                                    classification="ACCIDENTAL_REMOVAL_SUSPECTED",
                                )
                            )
                            removed_lines.append(
                                {
                                    "file": file_path,
                                    "line": line_num,
                                    "content": content,
                                    "source": "merged_tree",
                                }
                            )

        # Check candidate tree (direct diff)
        candidate_file_result = _run_git(
            ["show", f"{head_sha_resolved}:{file_path}"],
            cwd=repo_path,
            check=False,
        )
        if candidate_file_result.returncode == 0:
            candidate_content = candidate_file_result.stdout
            for line_num, content in added_lines:
                if content not in candidate_content:
                    # Check if PR intentionally deleted it
                    if content in pr_deleted_lines:
                        findings.append(
                            Finding(
                                file_path=file_path,
                                line_number=line_num,
                                content=content,
                                source="candidate_tree",
                                classification="INTENTIONAL_DELETION_REVIEW_REQUIRED",
                            )
                        )
                    else:
                        findings.append(
                            Finding(
                                file_path=file_path,
                                line_number=line_num,
                                content=content,
                                source="candidate_tree",
                                classification="ACCIDENTAL_REMOVAL_SUSPECTED",
                            )
                        )
                        removed_lines.append(
                            {
                                "file": file_path,
                                "line": line_num,
                                "content": content,
                                "source": "candidate_tree",
                            }
                        )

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
