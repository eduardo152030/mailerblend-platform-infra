"""Centrally managed, versioned agent identity registry.

Display names are resolved exclusively from the authenticated agent ID (the
`agent` value whose individual bearer credential validated in
`security.authenticate`). Callers can never supply, override or inject a
display label: the notification contract rejects unknown fields and this
module only reads configuration managed by the platform owner.

Changing an inference provider/model or onboarding a new agent is a
configuration change (registry entry + agent key), never a renderer change.
Historical payloads keep the raw authenticated agent ID; rendering resolves
the display name at delivery time against the registry versioned in Git, so
old records stay auditable and reproducible.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_REGISTRY_PATH = PACKAGE_DIR / "agent-identities.json"
REGISTRY_ENV_VAR = "AGENT_NOTIFICATIONS_IDENTITY_REGISTRY"

AGENT_ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{1,63}")
DISPLAY_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ()_,./+@-]{0,63}")
KNOWN_STATUSES = {"active", "legacy"}


@dataclass(frozen=True)
class AgentIdentity:
    """Resolved identity of one authenticated agent."""

    agent_id: str
    display_name: str
    provider: str | None = None
    model: str | None = None
    runtime: str | None = None
    status: str = "active"
    aliases: tuple[str, ...] = field(default=())
    note: str | None = None


class RegistryError(ValueError):
    """The configured identity registry is malformed; fail closed at load time."""


class IdentityRegistry:
    """Immutable lookup from authenticated agent ID to display identity."""

    def __init__(self, identities: dict[str, AgentIdentity], source: str, version: int):
        self._identities = identities
        self.source = source
        self.version = version

    @classmethod
    def load(cls, path: str | None = None) -> "IdentityRegistry":
        """Load the registry: explicit path, then env override, then packaged default."""
        selected = path or os.getenv(REGISTRY_ENV_VAR) or str(DEFAULT_REGISTRY_PATH)
        source = Path(selected)
        try:
            raw = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RegistryError(f"identity registry unreadable at {source}: {exc}") from exc
        if not isinstance(raw, dict) or not isinstance(raw.get("agents"), dict):
            raise RegistryError("identity registry requires an 'agents' object")
        version = raw.get("version", 1)
        if not isinstance(version, int) or version < 1:
            raise RegistryError("identity registry version must be a positive integer")
        identities: dict[str, AgentIdentity] = {}
        for agent_id, entry in raw["agents"].items():
            identities[agent_id] = cls._parse_entry(agent_id, entry)
        cls._reject_duplicate_active_displays(identities)
        return cls(identities, str(source), version)

    @staticmethod
    def _reject_duplicate_active_displays(identities: dict[str, AgentIdentity]) -> None:
        """Distinct active agents must not share a display label (case-insensitive).

        Prevents configuration that would make two authenticated identities
        indistinguishable in Telegram. Legacy entries are exempt: they exist
        to keep historical identities explicit, not to identify new emitters.
        Unknown (unregistered) authenticated IDs render their raw ID and can
        never adopt another agent's display name.
        """
        owners: dict[str, str] = {}
        for agent_id, identity in identities.items():
            if identity.status != "active":
                continue
            key = identity.display_name.strip().casefold()
            if key in owners:
                raise RegistryError(
                    f"duplicate display_name {identity.display_name!r} for distinct "
                    f"active agents {owners[key]!r} and {agent_id!r}"
                )
            owners[key] = agent_id

    @staticmethod
    def _parse_entry(agent_id: str, entry: object) -> AgentIdentity:
        if not isinstance(agent_id, str) or not AGENT_ID_PATTERN.fullmatch(agent_id):
            raise RegistryError(f"invalid agent id in registry: {agent_id!r}")
        if not isinstance(entry, dict):
            raise RegistryError(f"registry entry for {agent_id!r} must be an object")
        allowed = {"display_name", "provider", "model", "runtime", "status", "aliases", "note"}
        unknown = set(entry) - allowed
        if unknown:
            raise RegistryError(f"registry entry for {agent_id!r} has unsupported fields: {sorted(unknown)}")
        display = entry.get("display_name")
        if not isinstance(display, str) or not DISPLAY_NAME_PATTERN.fullmatch(display):
            raise RegistryError(f"invalid display_name for {agent_id!r}")
        status = entry.get("status", "active")
        if status not in KNOWN_STATUSES:
            raise RegistryError(f"invalid status for {agent_id!r}: {status!r}")
        aliases = entry.get("aliases", [])
        if not isinstance(aliases, list) or not all(isinstance(a, str) for a in aliases):
            raise RegistryError(f"aliases for {agent_id!r} must be a list of strings")
        metadata = {}
        for key in ("provider", "model", "runtime", "note"):
            value = entry.get(key)
            if value is not None and not isinstance(value, str):
                raise RegistryError(f"{key} for {agent_id!r} must be a string")
            metadata[key] = value
        return AgentIdentity(
            agent_id=agent_id, display_name=display, status=status,
            aliases=tuple(aliases), **metadata,
        )

    def resolve(self, agent_id: str) -> AgentIdentity:
        """Resolve a display identity deterministically, never attributing falsely.

        Known IDs render their configured display name. Unknown IDs render the
        raw authenticated ID unchanged: no invented label, no attribution.
        """
        known = self._identities.get(agent_id)
        if known is not None:
            return known
        return AgentIdentity(agent_id=agent_id, display_name=agent_id, status="unregistered")

    def display_name(self, agent_id: str) -> str:
        return self.resolve(agent_id).display_name

    def __contains__(self, agent_id: str) -> bool:
        return agent_id in self._identities


_default: IdentityRegistry | None = None


def default_registry() -> IdentityRegistry:
    """Lazy singleton so renderers keep working without explicit wiring."""
    global _default
    if _default is None:
        _default = IdentityRegistry.load()
    return _default
