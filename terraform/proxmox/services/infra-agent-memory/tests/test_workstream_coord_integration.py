"""Tests for pre-PR synchronization and semantic regression detection."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from workstream_coord.integration import (
    Finding,
    IntegrationReport,
    analyze_candidate,
    revalidate_report,
)


def _run_git(args: list[str], cwd: str, check: bool = True) -> subprocess.CompletedProcess:
    """Run a git command for test setup."""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr}")
    return result


class TestIntegrationAnalysis(unittest.TestCase):
    """Tests for integration analysis and semantic regression detection."""

    def setUp(self):
        """Create a temporary git repository with origin bare repo."""
        self.tmpdir = tempfile.TemporaryDirectory()
        self.base_dir = Path(self.tmpdir.name)

        # Create bare origin repo
        self.origin_dir = self.base_dir / "origin.git"
        self.origin_dir.mkdir()
        _run_git(["init", "--bare", "--initial-branch=main"], cwd=str(self.origin_dir))

        # Create primary checkout
        self.primary_dir = self.base_dir / "primary"
        self.primary_dir.mkdir()
        _run_git(["clone", str(self.origin_dir), "."], cwd=str(self.primary_dir))
        _run_git(["config", "user.email", "test@example.com"], cwd=str(self.primary_dir))
        _run_git(["config", "user.name", "Test User"], cwd=str(self.primary_dir))

        # Create initial commit on main
        (self.primary_dir / "README.md").write_text("# Test Repo\n")
        _run_git(["add", "README.md"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Initial commit"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))
        _run_git(["fetch", "origin"], cwd=str(self.primary_dir))

    def tearDown(self):
        """Clean up temporary directory."""
        self.tmpdir.cleanup()

    def test_clean_merge_no_semantic_regression(self):
        """Test that a clean merge with no semantic changes returns CLEAN status."""
        # Create a feature branch with isolated changes
        _run_git(["checkout", "-b", "feat/isolated"], cwd=str(self.primary_dir))
        (self.primary_dir / "feature.txt").write_text("Feature content\n")
        _run_git(["add", "feature.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Add feature"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        self.assertEqual(report.status, "CLEAN")
        # merged_tree_sha is set when merge simulation runs (even if no divergence)
        self.assertIsNotNone(report.merged_tree_sha)
        self.assertEqual(len(report.findings), 0)

    def test_main_advances_during_pr_prep_clean_merge(self):
        """Test that main advancing with isolated changes still allows clean merge."""
        # Create feature branch from initial state
        _run_git(["checkout", "-b", "feat/parallel"], cwd=str(self.primary_dir))
        (self.primary_dir / "feature.txt").write_text("Feature content\n")
        _run_git(["add", "feature.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Add feature"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        # Main advances with isolated change
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "main-update.txt").write_text("Main update\n")
        _run_git(["add", "main-update.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main update"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        self.assertEqual(report.status, "CLEAN")
        self.assertIsNotNone(report.merged_tree_sha)
        self.assertEqual(len(report.findings), 0)

    def test_two_branches_add_sections_to_same_file_conflict(self):
        """Test that two branches adding to same file creates textual conflict."""
        # Create roadmap file on main
        (self.primary_dir / "ROADMAP.md").write_text("# Roadmap\n\n## Phase 1\n")
        _run_git(["add", "ROADMAP.md"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Add roadmap"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Branch A adds section
        _run_git(["checkout", "-b", "feat/branch-a"], cwd=str(self.primary_dir))
        (self.primary_dir / "ROADMAP.md").write_text(
            "# Roadmap\n\n## Phase 1\n\n## Branch A Section\n"
        )
        _run_git(["add", "ROADMAP.md"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Branch A adds section"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        # Main adds different section
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "ROADMAP.md").write_text(
            "# Roadmap\n\n## Phase 1\n\n## Main Section\n"
        )
        _run_git(["add", "ROADMAP.md"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main adds section"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        self.assertEqual(report.status, "TEXTUAL_CONFLICT")
        self.assertIsNone(report.merged_tree_sha)
        self.assertTrue(any("ROADMAP.md" in f.file_path for f in report.findings))

    def test_clean_merge_silently_reverts_main_lines_blocked(self):
        """Test that a clean merge that silently reverts main lines is blocked."""
        # Create file on main with multiple lines
        (self.primary_dir / "config.txt").write_text(
            "line1\nline2\nline3\nline4\nline5\n"
        )
        _run_git(["add", "config.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Initial config"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Create feature branch from this state
        _run_git(["checkout", "-b", "feat/revert"], cwd=str(self.primary_dir))

        # Main adds line6 and modifies line3
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "config.txt").write_text(
            "line1\nline2\nline3-modified\nline4\nline5\nline6-added\n"
        )
        _run_git(["add", "config.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main updates config"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Feature branch reverts to old state (simulating stale tree)
        _run_git(["checkout", "feat/revert"], cwd=str(self.primary_dir))
        (self.primary_dir / "config.txt").write_text(
            "line1\nline2\nline3\nline4\nline5\n"
        )
        _run_git(["add", "config.txt"], cwd=str(self.primary_dir))
        # Use --allow-empty to ensure commit succeeds even if git thinks nothing changed
        _run_git(["commit", "-m", "Feature reverts config", "--allow-empty"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        self.assertEqual(report.status, "BLOCK_SEMANTIC_REGRESSION")
        self.assertTrue(any(f.classification == "ACCIDENTAL_REMOVAL_SUSPECTED" for f in report.findings))
        self.assertTrue(any("line6-added" in f.content for f in report.findings))

    def test_conflict_side_takeover_blocked(self):
        """Test that conflict resolution taking candidate's stale side is blocked."""
        # Create file on main with initial content
        (self.primary_dir / "shared.txt").write_text("original\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Initial shared"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Create feature branch and modify the file
        _run_git(["checkout", "-b", "feat/takeover"], cwd=str(self.primary_dir))
        (self.primary_dir / "shared.txt").write_text("feature-version\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Feature modifies shared"], cwd=str(self.primary_dir))

        # Main adds a new section (creating divergence)
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "shared.txt").write_text("original\nmain-added-section\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main adds section"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Now merge main into feature branch, resolving by taking feature side (dropping main's section)
        _run_git(["checkout", "feat/takeover"], cwd=str(self.primary_dir))
        merge_result = _run_git(["merge", "origin/main"], cwd=str(self.primary_dir), check=False)
        if merge_result.returncode != 0:
            # Resolve by taking feature side (this drops main's added section)
            (self.primary_dir / "shared.txt").write_text("feature-version\n")
            _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
            _run_git(["commit", "-m", "Resolve conflict: take feature side"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        # Should be blocked because main's section is missing in the candidate tree
        self.assertEqual(report.status, "BLOCK_SEMANTIC_REGRESSION")
        self.assertTrue(any("main-added-section" in f.content for f in report.findings))

    def test_intentional_deletion_review_required(self):
        """Test that intentional deletion of pre-existing line requires review."""
        # Create file on main with a line to be deleted
        (self.primary_dir / "data.txt").write_text("keep1\ndelete-me\nkeep2\n")
        _run_git(["add", "data.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Initial data"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Create feature branch that intentionally deletes the line
        _run_git(["checkout", "-b", "feat/intentional-delete"], cwd=str(self.primary_dir))
        (self.primary_dir / "data.txt").write_text("keep1\nkeep2\n")
        _run_git(["add", "data.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Remove obsolete line"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        # Main does NOT change data.txt (so no semantic regression from main's perspective)
        # but the PR itself deleted a pre-existing line, which should trigger review

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        # Should require review because PR deleted a pre-existing line
        self.assertEqual(report.status, "INTENTIONAL_DELETION_REVIEW_REQUIRED")
        self.assertTrue(any(f.classification == "INTENTIONAL_DELETION_REVIEW_REQUIRED" for f in report.findings))

    def test_indentation_only_change_is_clean(self):
        """Re-indenting a line without changing its content must not flag a deletion."""
        (self.primary_dir / "fmt.py").write_text("def f():\n    return 1\n")
        _run_git(["add", "fmt.py"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "add fmt"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))
        _run_git(["checkout", "-b", "feat/reindent"], cwd=str(self.primary_dir))
        (self.primary_dir / "fmt.py").write_text("def f():\n\n    return 1\n")
        _run_git(["add", "fmt.py"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "reindent"], cwd=str(self.primary_dir))
        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()
        report = analyze_candidate(repo_path=str(self.primary_dir), head_sha=head_sha, target_ref="origin/main")
        self.assertEqual(report.status, "CLEAN")

    def test_evidence_invalidation_when_sha_changes(self):
        """Test that report is invalidated when target or head SHA changes."""
        _run_git(["checkout", "-b", "feat/test"], cwd=str(self.primary_dir))
        (self.primary_dir / "test.txt").write_text("test\n")
        _run_git(["add", "test.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Test commit"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        # Report should be valid initially
        self.assertTrue(revalidate_report(report, report.target_sha, report.head_sha))

        # Invalidated when target changes
        self.assertFalse(revalidate_report(report, "different-target-sha", report.head_sha))

        # Invalidated when head changes
        self.assertFalse(revalidate_report(report, report.target_sha, "different-head-sha"))

    def test_textual_conflict_detection(self):
        """Test that textual conflicts are properly detected."""
        # Create conflicting file on main
        (self.primary_dir / "conflict.txt").write_text("base\n")
        _run_git(["add", "conflict.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Base conflict file"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Create feature branch with modification
        _run_git(["checkout", "-b", "feat/conflict"], cwd=str(self.primary_dir))
        (self.primary_dir / "conflict.txt").write_text("feature-modification\n")
        _run_git(["add", "conflict.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Feature modifies"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        # Main makes different modification
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "conflict.txt").write_text("main-modification\n")
        _run_git(["add", "conflict.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main modifies"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        self.assertEqual(report.status, "TEXTUAL_CONFLICT")
        self.assertIsNone(report.merged_tree_sha)
        self.assertTrue(any("conflict.txt" in f.file_path for f in report.findings))

    def test_report_json_serialization(self):
        """Test that IntegrationReport can be serialized to JSON."""
        _run_git(["checkout", "-b", "feat/json-test"], cwd=str(self.primary_dir))
        (self.primary_dir / "json.txt").write_text("json\n")
        _run_git(["add", "json.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "JSON test"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        # Should be JSON-serializable
        json_str = report.to_json()
        self.assertIsInstance(json_str, str)
        self.assertIn("target_sha", json_str)
        self.assertIn("head_sha", json_str)
        self.assertIn("status", json_str)

        dict_repr = report.to_dict()
        self.assertIsInstance(dict_repr, dict)
        self.assertEqual(dict_repr["status"], "CLEAN")

    def test_takeover_followup_commit_still_blocked(self):
        """Test that a follow-up commit after takeover doesn't hide the regression."""
        # Create file on main with initial content
        (self.primary_dir / "shared.txt").write_text("original\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Initial shared"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Create feature branch and modify the file
        _run_git(["checkout", "-b", "feat/takeover-followup"], cwd=str(self.primary_dir))
        (self.primary_dir / "shared.txt").write_text("feature-version\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Feature modifies shared"], cwd=str(self.primary_dir))

        # Main adds a new section (creating divergence)
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "shared.txt").write_text("original\nmain-added-section\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main adds section"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Now merge main into feature branch, resolving by taking feature side (dropping main's section)
        _run_git(["checkout", "feat/takeover-followup"], cwd=str(self.primary_dir))
        merge_result = _run_git(["merge", "origin/main"], cwd=str(self.primary_dir), check=False)
        if merge_result.returncode != 0:
            # Resolve by taking feature side (this drops main's added section)
            (self.primary_dir / "shared.txt").write_text("feature-version\n")
            _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
            _run_git(["commit", "-m", "Resolve conflict: take feature side"], cwd=str(self.primary_dir))

        # Add a follow-up commit on another file (doesn't fix the regression)
        (self.primary_dir / "followup.txt").write_text("unrelated change\n")
        _run_git(["add", "followup.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Follow-up unrelated commit"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        # Should still be blocked because main's section is missing
        self.assertEqual(report.status, "BLOCK_SEMANTIC_REGRESSION")
        self.assertTrue(any("main-added-section" in f.content for f in report.findings))

    def test_takeover_then_target_advances_again(self):
        """Test that takeover detection works even when target advances after the merge."""
        # Create file on main with initial content
        (self.primary_dir / "shared.txt").write_text("original\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Initial shared"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Create feature branch and modify the file
        _run_git(["checkout", "-b", "feat/takeover-advance"], cwd=str(self.primary_dir))
        (self.primary_dir / "shared.txt").write_text("feature-version\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Feature modifies shared"], cwd=str(self.primary_dir))

        # Main adds a new section (creating divergence)
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "shared.txt").write_text("original\nmain-added-section\n")
        _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main adds section"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Now merge main into feature branch, resolving by taking feature side (dropping main's section)
        _run_git(["checkout", "feat/takeover-advance"], cwd=str(self.primary_dir))
        merge_result = _run_git(["merge", "origin/main"], cwd=str(self.primary_dir), check=False)
        if merge_result.returncode != 0:
            # Resolve by taking feature side (this drops main's added section)
            (self.primary_dir / "shared.txt").write_text("feature-version\n")
            _run_git(["add", "shared.txt"], cwd=str(self.primary_dir))
            _run_git(["commit", "-m", "Resolve conflict: take feature side"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()

        # Target advances with another commit on a different file after the takeover merge
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "other.txt").write_text("new content\n")
        _run_git(["add", "other.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main adds unrelated file"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        # Should still be blocked because main's section is missing (semantic regression persists)
        self.assertEqual(report.status, "BLOCK_SEMANTIC_REGRESSION")
        self.assertTrue(any("main-added-section" in f.content for f in report.findings))

    def test_whole_file_deletion_detected(self):
        """Test that whole-file deletion is detected when main also modified the file."""
        # Create file on main with initial content
        (self.primary_dir / "deleteme.txt").write_text("line1\nline2\nline3\n")
        _run_git(["add", "deleteme.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Initial file to delete"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Create feature branch that deletes the file
        _run_git(["checkout", "-b", "feat/delete-file"], cwd=str(self.primary_dir))
        _run_git(["rm", "deleteme.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Delete obsolete file"], cwd=str(self.primary_dir))

        # Main also modifies the file (creating divergence)
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "deleteme.txt").write_text("line1\nline2-modified\nline3\n")
        _run_git(["add", "deleteme.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Main modifies file"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "feat/delete-file"], cwd=str(self.primary_dir)).stdout.strip()

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        # Should detect the whole-file deletion (not skip it)
        self.assertNotEqual(report.status, "CLEAN")
        self.assertTrue(any("deleteme.txt" in f.file_path for f in report.findings))

    def test_parallel_edits_same_existing_file_clean(self):
        """Test that parallel edits to different sections of the same file are clean."""
        # Create file on main with top and bottom sections
        (self.primary_dir / "config.txt").write_text("top-section\nmiddle\nbottom-section\n")
        _run_git(["add", "config.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Initial config"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        # Create feature branch that edits the top section
        _run_git(["checkout", "-b", "feat/edit-top"], cwd=str(self.primary_dir))
        (self.primary_dir / "config.txt").write_text("top-section-modified\nmiddle\nbottom-section\n")
        _run_git(["add", "config.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Edit top section"], cwd=str(self.primary_dir))

        # Main appends a new section at the bottom (parallel edit)
        _run_git(["checkout", "main"], cwd=str(self.primary_dir))
        (self.primary_dir / "config.txt").write_text("top-section\nmiddle\nbottom-section\nmain-appended-section\n")
        _run_git(["add", "config.txt"], cwd=str(self.primary_dir))
        _run_git(["commit", "-m", "Append section at bottom"], cwd=str(self.primary_dir))
        _run_git(["push", "origin", "main"], cwd=str(self.primary_dir))

        head_sha = _run_git(["rev-parse", "feat/edit-top"], cwd=str(self.primary_dir)).stdout.strip()

        report = analyze_candidate(
            repo_path=str(self.primary_dir),
            head_sha=head_sha,
            target_ref="origin/main",
        )

        # Should be clean: simulated merge preserves both edits
        self.assertEqual(report.status, "CLEAN")


if __name__ == "__main__":
    unittest.main()
