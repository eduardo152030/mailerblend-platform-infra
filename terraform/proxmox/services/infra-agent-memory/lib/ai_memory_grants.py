"""Declarative project-grant planning and reconciliation for CT640 ai-memory.

Pure, stdlib-only planning logic shared by ``bin/memory-grants`` and unit tests.
It never reads or prints credential values and never revokes unlisted grants.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

IDENTIFIER_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
VALID_LEVELS = frozenset({"read", "write"})
LEVEL_RANK = {"": 0, "read": 1, "write": 2}
RESERVED_USERNAMES = frozenset({"admin", "root"})


class ManifestError(ValueError):
    """Raised when the grants manifest is invalid."""


@dataclass(frozen=True)
class ProjectGrantSpec:
    workspace: str
    project: str
    grants: dict[str, str]

    @property
    def scope(self) -> str:
        return f"{self.workspace}/{self.project}"


@dataclass(frozen=True)
class Action:
    kind: str
    workspace: str = ""
    project: str = ""
    agent: str = ""
    level: str = ""

    def render(self) -> str:
        if self.kind == "create_user":
            return f"+ user add-human --username agent-{self.agent}"
        if self.kind == "ensure_project":
            return f"+ project create-and-restrict {self.workspace}/{self.project}"
        if self.kind == "restrict_project":
            return (
                f"+ project access --workspace {self.workspace} "
                f"--project {self.project} --mode restricted"
            )
        if self.kind == "grant":
            return (
                f"+ user grant --user agent-{self.agent} "
                f"--workspace {self.workspace} --project {self.project} --level {self.level}"
            )
        return f"+ {self.kind}"


@dataclass
class PlanResult:
    actions: list[Action] = field(default_factory=list)
    checked_grants: int = 0
    missing_projects: list[str] = field(default_factory=list)

    @property
    def converged(self) -> bool:
        return not self.actions


def validate_identifier(value: Any, kind: str) -> str:
    if not isinstance(value, str) or not IDENTIFIER_RE.fullmatch(value):
        raise ManifestError(
            f"invalid {kind} identifier {value!r}: expected ^[a-z0-9][a-z0-9_-]{{0,62}}$"
        )
    return value


def normalize_agent(value: Any) -> str:
    if not isinstance(value, str):
        raise ManifestError(f"agent name must be a string, got {value!r}")
    short = value[6:] if value.startswith("agent-") else value
    short = validate_identifier(short, "agent")
    if short in RESERVED_USERNAMES:
        raise ManifestError(f"refusing to manage reserved account 'agent-{short}'")
    return short


def parse_manifest(data: Any) -> list[ProjectGrantSpec]:
    if not isinstance(data, dict):
        raise ManifestError("manifest root must be a JSON object")
    if data.get("version") != 1:
        raise ManifestError(f"unsupported manifest version: {data.get('version')!r} (expected 1)")
    raw_projects = data.get("projects")
    if not isinstance(raw_projects, list) or not raw_projects:
        raise ManifestError("manifest 'projects' must be a non-empty list")

    specs: list[ProjectGrantSpec] = []
    seen_scopes: set[tuple[str, str]] = set()
    for idx, entry in enumerate(raw_projects):
        if not isinstance(entry, dict):
            raise ManifestError(f"projects[{idx}] must be an object")
        workspace = validate_identifier(entry.get("workspace"), "workspace")
        project = validate_identifier(entry.get("project"), "project")
        scope_key = (workspace, project)
        if scope_key in seen_scopes:
            raise ManifestError(f"duplicate project entry: {workspace}/{project}")
        seen_scopes.add(scope_key)

        raw_grants = entry.get("grants")
        if not isinstance(raw_grants, dict) or not raw_grants:
            raise ManifestError(f"projects[{idx}].grants must be a non-empty object")
        grants: dict[str, str] = {}
        for raw_agent, level in raw_grants.items():
            agent = normalize_agent(raw_agent)
            if not isinstance(level, str) or level not in VALID_LEVELS:
                raise ManifestError(
                    f"invalid level {level!r} for {workspace}/{project} agent {agent!r}: "
                    "expected 'read' or 'write'"
                )
            grants[agent] = level
        specs.append(ProjectGrantSpec(workspace=workspace, project=project, grants=grants))
    return specs


def load_manifest(path: Path) -> list[ProjectGrantSpec]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ManifestError(f"cannot read manifest {path}: {exc}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ManifestError(f"manifest {path} is not valid JSON: {exc}") from exc
    return parse_manifest(data)


def parse_project_grants(raw: str) -> dict[str, str]:
    """Parse `ai-memory project grants --json` output into {username: level}."""
    if not raw.strip():
        return {}
    try:
        rows = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid JSON from project grants: {exc}") from exc
    if not isinstance(rows, list):
        raise RuntimeError("unexpected project grants payload: expected a list")
    result: dict[str, str] = {}
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get("username"), str) and isinstance(row.get("level"), str):
            result[row["username"]] = row["level"]
    return result


def filter_specs(
    specs: list[ProjectGrantSpec],
    projects: list[str] | None = None,
    agents: list[str] | None = None,
) -> list[ProjectGrantSpec]:
    """Filter manifest specs by project name/scope and/or agent for targeted changes."""
    norm_agents = {normalize_agent(a) for a in agents} if agents else None
    norm_projects = set(projects or [])
    filtered: list[ProjectGrantSpec] = []
    for spec in specs:
        if projects and spec.project not in norm_projects and spec.scope not in norm_projects:
            continue
        grants = spec.grants
        if norm_agents is not None:
            grants = {a: lvl for a, lvl in grants.items() if a in norm_agents}
        if grants:
            filtered.append(ProjectGrantSpec(spec.workspace, spec.project, grants))
    if not filtered:
        raise ManifestError("filters matched no project/agent grants in the manifest")
    return filtered


def compute_plan(
    specs: list[ProjectGrantSpec],
    existing_users: set[str],
    project_grants: dict[tuple[str, str], dict[str, str] | None],
    project_modes: dict[tuple[str, str], str | None] | None = None,
) -> PlanResult:
    """Compute monotonic (upgrade-only) actions to converge CT640 to the manifest.

    Declared levels are minimum effective levels: an existing ``write`` grant
    satisfies ``read`` and is never downgraded implicitly. Existing projects
    must be ``restricted``; an ``open`` (or unknown/partially created) project
    is scheduled for restriction before grants are applied.
    """
    plan = PlanResult()
    known_users = set(existing_users)
    for spec in specs:
        key = (spec.workspace, spec.project)
        current = project_grants.get(key)
        mode = project_modes.get(key) if project_modes is not None else "restricted"
        if current is None:
            plan.missing_projects.append(spec.scope)
            plan.actions.append(Action(kind="ensure_project", workspace=spec.workspace, project=spec.project))
            current = {}
        elif mode != "restricted":
            plan.actions.append(Action(kind="restrict_project", workspace=spec.workspace, project=spec.project))
        for agent, level in spec.grants.items():
            plan.checked_grants += 1
            username = f"agent-{agent}"
            if username not in known_users:
                plan.actions.append(Action(kind="create_user", agent=agent))
                known_users.add(username)
            if LEVEL_RANK.get(current.get(username, ""), 0) < LEVEL_RANK[level]:
                plan.actions.append(
                    Action(
                        kind="grant",
                        workspace=spec.workspace,
                        project=spec.project,
                        agent=agent,
                        level=level,
                    )
                )
    return plan
