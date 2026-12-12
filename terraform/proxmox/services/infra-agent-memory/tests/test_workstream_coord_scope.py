"""Tests for deterministic workstream scope overlap detection."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from workstream_coord.scope import (
    ActiveScope,
    ScopeConflict,
    ScopeDecision,
    ScopeOutcome,
    check_scope_extension,
    check_scope_overlap,
    normalize_scope,
)


class TestNormalizeScope(unittest.TestCase):
    """Tests for normalize_scope function."""

    def test_absolute_path_inside_repo(self):
        """Absolute paths inside repo_root should be converted to relative POSIX paths."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            # Create a file path inside the repo
            test_file = repo_root / "src" / "main.py"
            test_file.parent.mkdir(parents=True)
            test_file.touch()

            result = normalize_scope(str(repo_root), [str(test_file)])
            self.assertEqual(result, ["src/main.py"])

    def test_relative_path(self):
        """Relative paths should be normalized to POSIX format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            result = normalize_scope(str(repo_root), ["src/main.py"])
            self.assertEqual(result, ["src/main.py"])

    def test_path_with_trailing_slash(self):
        """Paths with trailing slashes should have them stripped."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            result = normalize_scope(str(repo_root), ["src/components/"])
            self.assertEqual(result, ["src/components"])

    def test_path_with_dotdot_rejected(self):
        """Paths with '..' that escape the repo should be rejected."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            with self.assertRaises(ValueError):
                normalize_scope(str(repo_root), ["../outside/file.py"])

    def test_path_with_dotdot_inside_repo(self):
        """Paths with '..' that stay inside the repo should be normalized."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            result = normalize_scope(str(repo_root), ["src/../src/main.py"])
            self.assertEqual(result, ["src/main.py"])

    def test_multiple_paths(self):
        """Multiple paths should all be normalized."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            result = normalize_scope(
                str(repo_root), ["src/main.py", "lib/utils/helper.py", "README.md"]
            )
            self.assertEqual(result, ["src/main.py", "lib/utils/helper.py", "README.md"])

    def test_empty_path_list(self):
        """Empty path list should return empty result."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            result = normalize_scope(str(repo_root), [])
            self.assertEqual(result, [])

    def test_dot_relative_prefix_normalized(self):
        """'./src/a.py' should normalize identically to 'src/a.py'."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            result = normalize_scope(str(repo_root), ["./src/a.py", "src/a.py"])
            self.assertEqual(result, ["src/a.py", "src/a.py"])

    def test_repo_root_dot_normalizes_to_dot(self):
        """The repository root itself normalizes to '.'."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            self.assertEqual(normalize_scope(str(repo_root), ["."]), ["."])
            self.assertEqual(normalize_scope(str(repo_root), [str(repo_root)]), ["."])

    def test_cross_worktree_absolute_path(self):
        """Absolute paths from another worktree should be normalized correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Simulate two worktrees of the same repo
            main_repo = Path(tmpdir) / "main-repo"
            worktree = Path(tmpdir) / "worktree-feature"

            main_repo.mkdir()
            worktree.mkdir()

            # Create a file in the worktree
            test_file = worktree / "src" / "feature.py"
            test_file.parent.mkdir(parents=True)
            test_file.touch()

            # Normalize using worktree as root (simulating same repo, different worktree location)
            result = normalize_scope(str(worktree), [str(test_file)])
            self.assertEqual(result, ["src/feature.py"])


class TestCheckScopeOverlap(unittest.TestCase):
    """Tests for check_scope_overlap function."""

    def test_disjoint_paths_allow(self):
        """Disjoint paths should return ALLOW."""
        candidate = ["src/feature-a/main.py"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/feature-b/main.py"],
                exclusive=True,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.ALLOW)
        self.assertEqual(len(result.conflicts), 0)
        self.assertIsNone(result.actionable_hint)

    def test_identical_file_overlap_exclusive_blocks(self):
        """Identical file overlap with both exclusive should BLOCK."""
        candidate = ["src/main.py"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/main.py"],
                exclusive=True,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active, exclusive=True)
        self.assertEqual(result.outcome, ScopeOutcome.BLOCK_DUPLICATE_EXCLUSIVE)
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(result.conflicts[0].kind, "file_overlap")
        self.assertIn("exclusive", result.actionable_hint.lower())

    def test_identical_file_overlap_non_exclusive_coordinates(self):
        """Identical file overlap with non-exclusive should COORDINATE."""
        candidate = ["src/main.py"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/main.py"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertEqual(len(result.conflicts), 1)
        self.assertIsNotNone(result.actionable_hint)

    def test_directory_vs_nested_file_overlap(self):
        """Directory scope overlapping with nested file should be detected."""
        candidate = ["src/components"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/components/Button.tsx"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(result.conflicts[0].kind, "directory_overlap")

    def test_nested_file_vs_directory_overlap(self):
        """Nested file overlapping with directory scope should be detected."""
        candidate = ["src/components/Button.tsx"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/components"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(result.conflicts[0].kind, "directory_overlap")

    def test_shared_component_overlap(self):
        """Shared component overlap should require coordination."""
        candidate = ["docs/roadmap/PHASE4.md"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["docs/roadmap/"],
                exclusive=False,
                shared_components=["shared:roadmap"],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        # Should have both file overlap and shared component conflicts
        self.assertGreaterEqual(len(result.conflicts), 1)
        has_shared_component = any(c.kind == "shared_component" for c in result.conflicts)
        self.assertTrue(has_shared_component)

    def test_dot_root_overlaps_any_repo_path(self):
        """Repository root '.' must be treated as an ancestor of every path."""
        candidate = ["."]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/a.py"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertEqual(len(result.conflicts), 1)

    def test_dot_root_vs_disjoint_path_still_overlaps(self):
        """'.' overlaps every repo-relative path regardless of exclusivity."""
        result = check_scope_overlap(["."], [], exclusive=True)
        self.assertEqual(result.outcome, ScopeOutcome.ALLOW)

        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/a.py"],
                exclusive=True,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]
        result = check_scope_overlap(["."], active, exclusive=True)
        self.assertEqual(result.outcome, ScopeOutcome.BLOCK_DUPLICATE_EXCLUSIVE)

    def test_shared_component_requires_candidate_side_match(self):
        """An unrelated candidate must not be flagged by an active shared tag alone."""
        candidate = ["src/feature.py"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["docs/roadmap/PLAN.md"],
                exclusive=False,
                shared_components=["shared:roadmap"],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.ALLOW)
        self.assertEqual(len(result.conflicts), 0)

    def test_shared_component_candidate_match_flags(self):
        """A candidate path containing the component name is flagged."""
        candidate = ["docs/roadmap/PLAN.md"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/other.py"],
                exclusive=False,
                shared_components=["shared:roadmap"],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertTrue(any(c.kind == "shared_component" for c in result.conflicts))

    def test_concurrent_pr_overlap(self):
        """Overlap with concurrent PR changed files should require coordination."""
        candidate = ["src/main.py", "src/utils.py"]
        active: list[ActiveScope] = []
        pr_changed_files = ["src/main.py", "src/config.py"]

        result = check_scope_overlap(candidate, active, pr_changed_files)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(result.conflicts[0].kind, "pr_concurrent")
        self.assertIn("concurrent", result.actionable_hint.lower())

    def test_multiple_active_scopes(self):
        """Multiple active scopes should all be checked."""
        candidate = ["src/main.py"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/feature-a.py"],
                exclusive=True,
                shared_components=[],
                owner_agent="agent-1",
            ),
            ActiveScope(
                workstream_id="ws-2",
                paths=["src/main.py"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-2",
            ),
        ]

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(result.conflicts[0].workstream_id, "ws-2")

    def test_no_active_scopes_allow(self):
        """No active scopes should return ALLOW."""
        candidate = ["src/main.py"]
        active: list[ActiveScope] = []

        result = check_scope_overlap(candidate, active)
        self.assertEqual(result.outcome, ScopeOutcome.ALLOW)
        self.assertEqual(len(result.conflicts), 0)

    def test_exclusive_and_non_exclusive_mixed(self):
        """Mixed exclusive and non-exclusive overlaps should prioritize blocking."""
        candidate = ["src/main.py", "src/utils.py"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/main.py"],
                exclusive=True,
                shared_components=[],
                owner_agent="agent-1",
            ),
            ActiveScope(
                workstream_id="ws-2",
                paths=["src/utils.py"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-2",
            ),
        ]

        result = check_scope_overlap(candidate, active, exclusive=True)
        # Should BLOCK because of the exclusive overlap
        self.assertEqual(result.outcome, ScopeOutcome.BLOCK_DUPLICATE_EXCLUSIVE)
        self.assertEqual(len(result.conflicts), 2)


class TestCheckScopeExtension(unittest.TestCase):
    """Tests for check_scope_extension function."""

    def test_disjoint_extension_allow(self):
        """Extension with disjoint new paths should ALLOW."""
        previous = ["src/feature-a/main.py"]
        new = ["src/feature-a/main.py", "src/feature-b/helper.py"]
        active: list[ActiveScope] = []

        result = check_scope_extension(previous, new, active)
        self.assertEqual(result.outcome, ScopeOutcome.ALLOW)
        self.assertEqual(len(result.conflicts), 0)

    def test_extension_with_conflict(self):
        """Extension introducing conflicting paths should detect conflict."""
        previous = ["src/feature-a/main.py"]
        new = ["src/feature-a/main.py", "src/shared/utils.py"]
        active = [
            ActiveScope(
                workstream_id="ws-1",
                paths=["src/shared/utils.py"],
                exclusive=False,
                shared_components=[],
                owner_agent="agent-1",
            )
        ]

        result = check_scope_extension(previous, new, active)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertEqual(len(result.conflicts), 1)

    def test_no_new_paths_allow(self):
        """Extension with no new paths should ALLOW."""
        previous = ["src/feature-a/main.py"]
        new = ["src/feature-a/main.py"]
        active: list[ActiveScope] = []

        result = check_scope_extension(previous, new, active)
        self.assertEqual(result.outcome, ScopeOutcome.ALLOW)
        self.assertEqual(len(result.conflicts), 0)

    def test_extension_with_pr_conflict(self):
        """Extension introducing paths that conflict with PR should detect it."""
        previous = ["src/feature-a/main.py"]
        new = ["src/feature-a/main.py", "src/config.py"]
        active: list[ActiveScope] = []
        pr_changed_files = ["src/config.py"]

        result = check_scope_extension(previous, new, active, pr_changed_files)
        self.assertEqual(result.outcome, ScopeOutcome.COORDINATE_REQUIRED)
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(result.conflicts[0].kind, "pr_concurrent")


class TestIntegration(unittest.TestCase):
    """Integration tests combining normalization and overlap detection."""

    def test_full_workflow(self):
        """Test complete workflow: normalize paths then check overlap."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir) / "repo"
            repo_root.mkdir()

            # Simulate candidate workstream declaring files
            candidate_raw = [str(repo_root / "src" / "main.py"), str(repo_root / "docs")]
            candidate_normalized = normalize_scope(str(repo_root), candidate_raw)

            # Active scope from another workstream
            active = [
                ActiveScope(
                    workstream_id="ws-existing",
                    paths=["src/utils.py"],
                    exclusive=True,
                    shared_components=[],
                    owner_agent="agent-other",
                )
            ]

            result = check_scope_overlap(candidate_normalized, active)
            self.assertEqual(result.outcome, ScopeOutcome.ALLOW)

    def test_cross_worktree_normalization(self):
        """Test normalization with paths from different worktree locations."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Simulate main repo and a worktree
            main_repo = Path(tmpdir) / "main"
            worktree = Path(tmpdir) / "worktree-feature"

            main_repo.mkdir()
            worktree.mkdir()

            # Create file in worktree
            feature_file = worktree / "src" / "feature.py"
            feature_file.parent.mkdir(parents=True)
            feature_file.touch()

            # Normalize using worktree as root (simulating same repo structure)
            normalized = normalize_scope(str(worktree), [str(feature_file)])
            self.assertEqual(normalized, ["src/feature.py"])

    def test_shared_candidate_vs_exclusive_active_requires_coordination(self) -> None:
        active = [
            ActiveScope(
                workstream_id="ws-exclusive",
                paths=["docs/roadmap/CURRENT-STATUS.md"],
                exclusive=True,
                shared_components=[],
                owner_agent="mca",
            )
        ]
        decision = check_scope_overlap(
            ["docs/roadmap/CURRENT-STATUS.md"], active, exclusive=False
        )
        self.assertEqual(decision.outcome, ScopeOutcome.COORDINATE_REQUIRED)

    def test_exclusive_candidate_vs_exclusive_active_blocks(self) -> None:
        active = [
            ActiveScope(
                workstream_id="ws-exclusive",
                paths=["docs/roadmap/CURRENT-STATUS.md"],
                exclusive=True,
                shared_components=[],
                owner_agent="mca",
            )
        ]
        decision = check_scope_overlap(
            ["docs/roadmap/CURRENT-STATUS.md"], active, exclusive=True
        )
        self.assertEqual(decision.outcome, ScopeOutcome.BLOCK_DUPLICATE_EXCLUSIVE)

    def test_scope_extension_ignores_own_previous_scope(self) -> None:
        previous = ["docs/runbooks/A.md"]
        active = [
            ActiveScope(
                workstream_id="ws-self",
                paths=["docs/runbooks/A.md", "docs/runbooks/B.md"],
                exclusive=True,
                shared_components=[],
                owner_agent="kimi",
            )
        ]
        decision = check_scope_extension(
            previous, ["docs/runbooks/A.md", "docs/runbooks/C.md"], active, self_workstream_id="ws-self"
        )
        self.assertEqual(decision.outcome, ScopeOutcome.ALLOW)


if __name__ == "__main__":
    unittest.main()
