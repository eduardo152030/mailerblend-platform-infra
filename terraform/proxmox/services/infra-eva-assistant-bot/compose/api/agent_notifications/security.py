"""Authentication and runtime settings; secrets are never logged."""
from __future__ import annotations

import hmac
import json
import os
import re
from dataclasses import dataclass


class AuthError(PermissionError):
    pass


@dataclass(frozen=True)
class Settings:
    enabled: bool
    gateway_token: str
    monitoring_token: str
    agent_keys: dict[str, str]
    owner_username: str
    max_attempts: int = 5
    poll_seconds: float = 2.0
    send_interval_seconds: float = 1.1
    requests_per_minute: int = 30
    content_retention_days: int = 30
    metadata_retention_days: int = 90
    recovery_interval_seconds: float = 5.0
    heartbeat_interval_seconds: float = 5.0
    heartbeat_stale_seconds: int = 15

    @classmethod
    def load(cls) -> "Settings":
        enabled = os.getenv("AGENT_NOTIFICATIONS_ENABLED", "false").lower() == "true"
        try:
            keys = json.loads(os.getenv("AGENT_NOTIFICATIONS_AGENT_KEYS", "{}"))
        except json.JSONDecodeError as exc:
            raise RuntimeError("invalid agent key configuration") from exc
        if not isinstance(keys, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in keys.items()):
            raise RuntimeError("agent keys must be a string map")
        return cls(
            enabled=enabled,
            gateway_token=os.getenv("AGENT_NOTIFICATIONS_GATEWAY_TOKEN", ""),
            monitoring_token=os.getenv("AGENT_NOTIFICATIONS_MONITORING_TOKEN", ""),
            agent_keys=keys,
            owner_username=os.getenv("AGENT_NOTIFICATIONS_OWNER_USERNAME", ""),
            max_attempts=int(os.getenv("AGENT_NOTIFICATIONS_MAX_ATTEMPTS", "5")),
            poll_seconds=float(os.getenv("AGENT_NOTIFICATIONS_POLL_SECONDS", "2")),
            send_interval_seconds=float(os.getenv("AGENT_NOTIFICATIONS_SEND_INTERVAL_SECONDS", "1.1")),
            requests_per_minute=int(os.getenv("AGENT_NOTIFICATIONS_REQUESTS_PER_MINUTE", "30")),
            content_retention_days=int(os.getenv("AGENT_NOTIFICATIONS_CONTENT_RETENTION_DAYS", "30")),
            metadata_retention_days=int(os.getenv("AGENT_NOTIFICATIONS_METADATA_RETENTION_DAYS", "90")),
            recovery_interval_seconds=float(os.getenv("AGENT_NOTIFICATIONS_RECOVERY_INTERVAL_SECONDS", "5")),
            heartbeat_interval_seconds=float(os.getenv("AGENT_NOTIFICATIONS_HEARTBEAT_INTERVAL_SECONDS", "5")),
            heartbeat_stale_seconds=int(os.getenv("AGENT_NOTIFICATIONS_HEARTBEAT_STALE_SECONDS", "15")),
        )

    def require_ready(self) -> None:
        if not self.enabled:
            raise AuthError("agent notifications are disabled")
        if not self.gateway_token or not self.monitoring_token or not self.agent_keys or not self.owner_username:
            raise RuntimeError("incomplete agent notification configuration")


def secure_equal(left: str, right: str) -> bool:
    return bool(left and right) and hmac.compare_digest(left.encode(), right.encode())


def require_pinned_image_if_configured() -> None:
    if os.getenv("AGENT_NOTIFICATIONS_REQUIRE_PINNED_IMAGE", "false").lower() != "true":
        return
    reference = os.getenv("EVA_BACKEND_IMAGE", "eva-backend:latest")
    if not re.fullmatch(r"eva-backend:sha-[0-9a-f]{40}", reference):
        raise RuntimeError("agent notifications requires EVA_BACKEND_IMAGE=eva-backend:sha-<40-char-SHA>")


def authenticate_monitoring(settings: Settings, authorization: str) -> None:
    if not authorization.startswith("Bearer ") or not secure_equal(authorization[7:], settings.monitoring_token):
        raise AuthError("invalid monitoring credentials")


def authenticate(settings: Settings, gateway: str, agent: str, authorization: str) -> None:
    settings.require_ready()
    if not secure_equal(gateway, settings.gateway_token):
        raise AuthError("invalid gateway credentials")
    if not authorization.startswith("Bearer "):
        raise AuthError("agent bearer credential required")
    expected = settings.agent_keys.get(agent, "")
    if not secure_equal(authorization[7:], expected):
        raise AuthError("agent is not authorized")
