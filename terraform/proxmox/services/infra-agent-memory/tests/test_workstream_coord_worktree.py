"""Tests for Git worktree lifecycle coordination wrapper."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from workstream_coord.scope import ActiveScope, ScopeOutcome
from workstream_coord.worktree import (
    BranchNamingError,
    RepoInfo,
    WorktreeValidation,
    create_worktree,
    inspect_repo,
    validate_new_worktree,
)


def _run_git(args: list[str], cwd: str) -> subprocess.CompletedProcess:
    """Run a git command for test setup."""
    return subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


class TestWorktreeLifecycle(unittest.TestCase):
    """Tests for worktree lifecycle coordination."""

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
        self.operator_dir = self.base_dir / "operator"
        _run_git(["worktree", "add", "-b", "feat/operator", str(self.operator_dir), "origin/main"], cwd=str(self.primary_dir))

    def tearDown(self):
        """Clean up temporary directory."""
        self.tmpdir.cleanup()

    def test_inspect_repo_identity(self):
        """Test that inspect_repo returns correct repository identity."""
        info = inspect_repo(str(self.primary_dir))

        self.assertEqual(info.repo_root, str(self.primary_dir.resolve()))
        self.assertIn(".git", info.git_common_dir)
        self.assertEqual(info.current_branch, "main")
        self.assertEqual(len(info.head_sha), 40)
        self.assertEqual(len(info.worktrees), 2)
        self.assertEqual(info.worktrees[0]["branch"], "main")

    def test_base_sha_capture(self):
        """Test that validate_new_worktree captures the correct base SHA."""
        validation = validate_new_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-worktree",
            base_ref="origin/main",
        )

        self.assertTrue(validation.allowed)
        self.assertEqual(len(validation.base_sha), 40)

        # Verify the SHA matches origin/main
        result = _run_git(["rev-parse", "origin/main"], cwd=str(self.primary_dir))
        self.assertEqual(validation.base_sha, result.stdout.strip())

    def test_branch_naming_convention_enforced(self):
        """Test that invalid branch names are rejected."""
        validation = validate_new_worktree(
            repo_path=str(self.operator_dir),
            branch="invalid-branch-name",
        )

        self.assertFalse(validation.allowed)
        self.assertIn("does not follow <type>/<slug> convention", validation.errors[0])

    def test_branch_naming_convention_valid_types(self):
        """Test that valid branch names with various types are accepted."""
        valid_branches = [
            "feat/my-feature",
            "fix/bug-123",
            "chore/update-deps",
            "docs/readme-update",
            "refactor/cleanup",
        ]

        for branch in valid_branches:
            with self.subTest(branch=branch):
                validation = validate_new_worktree(
                    repo_path=str(self.operator_dir),
                    branch=branch,
                )
                # Should not fail on naming (may fail on other checks)
                if not validation.allowed:
                    self.assertNotIn("does not follow <type>/<slug> convention", str(validation.errors))

    def test_branch_ownership_conflict(self):
        """Test that existing branch is rejected unless allow_existing_branch=True."""
        # Create a branch first
        _run_git(["branch", "feat/existing-branch"], cwd=str(self.primary_dir))

        # Try to create worktree with same branch name
        validation = validate_new_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/existing-branch",
        )

        self.assertFalse(validation.allowed)
        self.assertIn("already exists", validation.errors[0])

        # Should succeed with allow_existing_branch=True
        validation = validate_new_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/existing-branch",
            allow_existing_branch=True,
        )

        self.assertTrue(validation.allowed)
        self.assertIn("Reusing existing branch", str(validation.warnings))

    def test_dirty_and_untracked_detection(self):
        """Test that dirty and untracked files are reported as warnings."""
        # Create dirty file
        (self.operator_dir / "README.md").write_text("# Modified\n")

        # Create untracked file
        (self.operator_dir / "untracked.txt").write_text("untracked\n")

        validation = validate_new_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-dirty",
        )

        self.assertTrue(validation.allowed)
        self.assertTrue(any("dirty" in w.lower() for w in validation.warnings))
        self.assertTrue(any("untracked" in w.lower() for w in validation.warnings))

    def test_disjoint_scope_allows(self):
        """Test that disjoint scope results in ALLOW outcome."""
        active_scopes = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/module-a/"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        validation = validate_new_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-disjoint",
            declared_scope=["src/module-b/"],
            active_workstreams=active_scopes,
        )

        self.assertTrue(validation.allowed)
        self.assertEqual(validation.outcome, ScopeOutcome.ALLOW)

    def test_overlapping_exclusive_scope_blocks(self):
        """Test that overlapping exclusive scope results in BLOCK_DUPLICATE_EXCLUSIVE."""
        active_scopes = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/module-a/"],
                exclusive=True,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        validation = validate_new_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-exclusive-conflict",
            declared_scope=["src/module-a/"],
            active_workstreams=active_scopes,
            exclusive=True,
        )

        self.assertFalse(validation.allowed)
        self.assertEqual(validation.outcome, ScopeOutcome.BLOCK_DUPLICATE_EXCLUSIVE)
        self.assertIn("exclusive workstream", validation.errors[0])

    def test_overlapping_non_exclusive_scope_coordinates(self):
        """Test that overlapping non-exclusive scope results in COORDINATE_REQUIRED."""
        active_scopes = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/module-a/"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        validation = validate_new_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-coordinate",
            declared_scope=["src/module-a/"],
            active_workstreams=active_scopes,
        )

        self.assertTrue(validation.allowed)
        self.assertEqual(validation.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertTrue(any("Coordinate" in w for w in validation.warnings))

    def test_create_worktree_leaves_primary_untouched(self):
        """Test that creating a worktree does not modify the primary checkout."""
        # Record primary state
        primary_head_before = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()
        primary_branch_before = _run_git(["branch", "--show-current"], cwd=str(self.primary_dir)).stdout.strip()

        # Create worktree outside primary checkout
        worktree_dir = self.base_dir / "worktrees" / "feat-test-worktree"
        worktree_dir.parent.mkdir(parents=True)

        validation = create_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-worktree",
            target_dir=str(worktree_dir),
        )

        self.assertTrue(validation.allowed)

        # Verify primary checkout is unchanged
        primary_head_after = _run_git(["rev-parse", "HEAD"], cwd=str(self.primary_dir)).stdout.strip()
        primary_branch_after = _run_git(["branch", "--show-current"], cwd=str(self.primary_dir)).stdout.strip()

        self.assertEqual(primary_head_before, primary_head_after)
        self.assertEqual(primary_branch_before, primary_branch_after)

        # Verify worktree was created
        self.assertTrue(worktree_dir.exists())
        self.assertTrue((worktree_dir / ".git").exists())

    def test_create_worktree_records_metadata(self):
        """Test that create_worktree records metadata JSON file."""
        worktree_dir = self.base_dir / "worktrees" / "feat-metadata-test"
        worktree_dir.parent.mkdir(parents=True)

        validation = create_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/metadata-test",
            target_dir=str(worktree_dir),
        )

        self.assertTrue(validation.allowed)

        # Check metadata file exists
        info = inspect_repo(str(self.primary_dir))
        metadata_dir = Path(info.git_common_dir) / "workstream-coord"
        metadata_file = metadata_dir / "feat_metadata-test.json"

        self.assertTrue(metadata_file.exists())

        import json
        with open(metadata_file) as f:
            metadata = json.load(f)

        self.assertEqual(metadata["branch"], "feat/metadata-test")
        self.assertEqual(metadata["base_sha"], validation.base_sha)
        self.assertEqual(metadata["worktree_path"], str(worktree_dir.resolve()))

    def test_coordinate_required_requires_acknowledgment(self):
        """Test that COORDINATE_REQUIRED requires explicit acknowledgment to proceed."""
        active_scopes = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/module-a/"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        worktree_dir = self.base_dir / "worktrees" / "feat-test-coordinate"
        worktree_dir.parent.mkdir(parents=True)

        # Without acknowledgment, should fail
        validation = create_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-coordinate",
            target_dir=str(worktree_dir),
            declared_scope=["src/module-a/"],
            active_workstreams=active_scopes,
        )

        self.assertFalse(validation.allowed)
        self.assertIn("acknowledge_coordinate_required=True", validation.errors[0])

        # With acknowledgment, should succeed
        worktree_dir2 = self.base_dir / "worktrees" / "feat-test-coordinate-2"
        validation = create_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-coordinate-2",
            target_dir=str(worktree_dir2),
            declared_scope=["src/module-a/"],
            active_workstreams=active_scopes,
            acknowledge_coordinate_required=True,
        )

        self.assertTrue(validation.allowed)

    def test_primary_checkout_rejected_as_write_target(self):
        """Test that primary checkout is rejected as a write target."""
        # Create a worktree first
        worktree_dir = self.base_dir / "worktrees" / "feat-test-primary-reject"
        worktree_dir.parent.mkdir(parents=True)

        create_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/test-primary-reject",
            target_dir=str(worktree_dir),
        )

        # Try to create a worktree with target inside the primary checkout
        target_inside = self.primary_dir / "worktrees" / "should-fail"
        validation = create_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/inside-primary",
            target_dir=str(target_inside),
        )

        # Should fail because target is inside primary checkout
        self.assertFalse(validation.allowed)
        self.assertIn("primary checkout", validation.errors[0].lower())

        # Operating from the primary checkout (or any subdirectory) is also rejected
        subdir = self.primary_dir / "subdir"
        subdir.mkdir()
        for path in (self.primary_dir, subdir):
            direct = validate_new_worktree(repo_path=str(path), branch="feat/from-primary")
            self.assertFalse(direct.allowed)
            self.assertIn("primary checkout", direct.errors[0].lower())


    def test_create_worktree_fenced_stale_generation_rejected(self):
        """Test that a stale owner cannot create a worktree under run_guarded fencing."""
        from workstream_coord.reservations import ReservationStore, StaleGenerationError

        store = ReservationStore(db_path=self.base_dir / "reservations.db")
        reservation_key = "worktree:feat/fenced-test"

        # Owner A acquires gen 1 with a short TTL.
        r_a = store.acquire(reservation_key, "agent-A", "ws-A", "proj-1", 0.0)
        self.assertEqual(r_a.generation, 1)

        # Owner B takes over (gen 2) — the old lease is already expired.
        import time as _time
        _time.sleep(0.05)
        r_b = store.acquire(reservation_key, "agent-B", "ws-B", "proj-1", 60.0)
        self.assertEqual(r_b.generation, 2)

        # Owner A tries to create worktree with stale gen 1 — must raise StaleGenerationError.
        worktree_dir = self.base_dir / "worktrees" / "feat-fenced-stale"
        worktree_dir.parent.mkdir(parents=True)

        with self.assertRaises(StaleGenerationError):
            create_worktree(
                repo_path=str(self.operator_dir),
                branch="feat/fenced-test",
                target_dir=str(worktree_dir),
                store=store,
                reservation_key=reservation_key,
                owner_agent="agent-A",
                generation=r_a.generation,
            )

        # Worktree directory and metadata must NOT exist.
        self.assertFalse(worktree_dir.exists())
        info = inspect_repo(str(self.primary_dir))
        metadata_file = Path(info.git_common_dir) / "workstream-coord" / "feat_fenced-test.json"
        self.assertFalse(metadata_file.exists())

    def test_create_worktree_fenced_current_generation_succeeds(self):
        """Test that the current owner can create a worktree under run_guarded fencing."""
        from workstream_coord.reservations import ReservationStore

        store = ReservationStore(db_path=self.base_dir / "reservations.db")
        reservation_key = "worktree:feat/fenced-ok"

        r_a = store.acquire(reservation_key, "agent-A", "ws-A", "proj-1", 60.0)

        worktree_dir = self.base_dir / "worktrees" / "feat-fenced-ok"
        worktree_dir.parent.mkdir(parents=True)

        validation = create_worktree(
            repo_path=str(self.operator_dir),
            branch="feat/fenced-ok",
            target_dir=str(worktree_dir),
            store=store,
            reservation_key=reservation_key,
            owner_agent="agent-A",
            generation=r_a.generation,
        )

        self.assertTrue(validation.allowed)
        self.assertTrue(worktree_dir.exists())

        info = inspect_repo(str(self.primary_dir))
        metadata_file = Path(info.git_common_dir) / "workstream-coord" / "feat_fenced-ok.json"
        self.assertTrue(metadata_file.exists())


if __name__ == "__main__":
    unittest.main()