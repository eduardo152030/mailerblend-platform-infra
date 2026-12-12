#!/usr/bin/env python3
"""Idempotent per-agent bearer key provisioning for EVA agent notifications.

Adds missing agent IDs to AGENT_NOTIFICATIONS_AGENT_KEYS in the EVA ``.env``
without overwriting existing keys, writing a 0600 backup and atomically
replacing the env file. Raw keys are never included in the JSON summary;
``--emit-client-config`` prints only the client dotenv payload on stdout so it
can be piped directly into a 0600 file over SSH.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import secrets
import sys
import tempfile
from pathlib import Path

AGENT_ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{1,63}")
KEYS_VAR = "AGENT_NOTIFICATIONS_AGENT_KEYS"
DEFAULT_URL = "https://infra-pulpo.mailerblend.com/webhook/agent-notifications/v1"


def fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1]
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, str) else value[1:-1]
        except json.JSONDecodeError:
            return value[1:-1]
    return value


def parse_env_lines(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            raise ValueError("invalid dotenv line")
        key, value = line.split("=", 1)
        values[key.strip()] = unquote(value.strip())
    return values


def secret_var_name(agent: str) -> str:
    if "." in agent or "_" in agent:
        raise ValueError(f"agent {agent!r} is ambiguous for secrets-file variable names")
    return f"AGENT_NOTIFICATIONS_{agent.upper().replace('-', '_')}_KEY"


@contextlib.contextmanager
def env_lock(env_path: Path, exclusive: bool = True):
    """Serialize the full read-modify-write cycle; dry-run never creates files."""
    lock_path = env_path.with_name(env_path.name + ".agent-keys.lock")
    if not exclusive and not lock_path.exists():
        yield
        return
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600) if exclusive else os.open(lock_path, os.O_RDONLY)
    try:
        if exclusive:
            os.chmod(lock_path, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def upsert_env_line(text: str, key: str, value: str) -> str:
    lines = text.splitlines()
    prefix = key + "="
    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if stripped.startswith("export "):
            stripped = stripped[len("export "):].lstrip()
        if stripped.startswith(prefix) and not stripped.startswith("#"):
            lines[idx] = f"{key}={value}"
            return "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    if lines and lines[-1] == "":
        lines.insert(-1, f"{key}={value}")
    else:
        lines.append(f"{key}={value}")
    return "\n".join(lines) + "\n"


def atomic_write_private(path: Path, content: str, backup: bool = False) -> Path | None:
    """Write a 0600 file atomically; optionally keep a 0600 timestamped backup."""
    path.parent.mkdir(parents=True, exist_ok=True)
    backup_path: Path | None = None
    if backup and path.exists():
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        for suffix in ("", *(f"-{n}" for n in range(1, 100))):
            candidate = path.with_name(f"{path.name}.bak.{stamp}{suffix}")
            try:
                fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(path.read_text(encoding="utf-8"))
            backup_path = candidate
            break
        else:
            raise RuntimeError(f"could not allocate backup for {path}")
    tmp_name = ""
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
        ) as handle:
            tmp_name = handle.name
            os.chmod(tmp_name, 0o600)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
        os.chmod(path, 0o600)
    finally:
        if tmp_name and os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return backup_path


def format_client_config(agent: str, token: str, url: str) -> str:
    return (
        f"# Individual EVA notification credential for {agent}; keep mode 0600.\n"
        f"AGENT_NOTIFY_URL={url}\n"
        f"AGENT_NOTIFY_TOKEN={token}\n"
        f"AGENT_NOTIFY_AGENT={agent}\n"
    )


def remove_env_line(text: str, key: str) -> str:
    lines = text.splitlines()
    prefix = key + "="
    kept = []
    for raw_line in lines:
        stripped = raw_line.strip()
        if stripped.startswith("export "):
            stripped = stripped[len("export "):].lstrip()
        if stripped.startswith(prefix) and not stripped.startswith("#"):
            continue
        kept.append(raw_line)
    return "\n".join(kept) + ("\n" if kept else "")


def provision(
    env_path: Path,
    agents: list[str],
    url: str = DEFAULT_URL,
    apply: bool = False,
    rotate: bool = False,
    secrets_path: Path | None = None,
    restore_backup: Path | None = None,
) -> tuple[list[dict[str, str]], dict[str, str]]:
    for agent in agents:
        if not AGENT_ID_PATTERN.fullmatch(agent):
            raise ValueError(f"invalid agent id: {agent!r}")
    if secrets_path is not None:
        for agent in agents:
            secret_var_name(agent)
    with env_lock(env_path, exclusive=apply):
        return _provision_locked(env_path, agents, apply, rotate, secrets_path, restore_backup)


def _provision_locked(
    env_path: Path,
    agents: list[str],
    apply: bool,
    rotate: bool,
    secrets_path: Path | None,
    restore_backup: Path | None = None,
) -> tuple[list[dict[str, str]], dict[str, str]]:
    original_env = env_path.read_text(encoding="utf-8")
    env_values = parse_env_lines(original_env)
    try:
        keys = json.loads(env_values.get(KEYS_VAR, "{}"))
        backup_keys = (
            json.loads(parse_env_lines(restore_backup.read_text(encoding="utf-8"))[KEYS_VAR])
            if restore_backup is not None else None
        )
    except (json.JSONDecodeError, KeyError) as exc:
        raise ValueError(f"invalid {KEYS_VAR} JSON in env or backup file") from exc
    if not isinstance(keys, dict) or not all(
        isinstance(k, str) and isinstance(v, str) and v for k, v in keys.items()
    ):
        raise ValueError(f"{KEYS_VAR} must be a non-empty string map")
    if backup_keys is not None and (
        not isinstance(backup_keys, dict) or not all(isinstance(v, str) and v for v in backup_keys.values())
    ):
        raise ValueError("backup keys must be a non-empty string map")

    results: list[dict[str, str]] = []
    effective: dict[str, str] = {}
    changed = False
    for agent in dict.fromkeys(agents):
        existed = agent in keys
        if backup_keys is not None:
            if not apply:
                status = "would_restore" if agent in backup_keys else "would_remove"
                token = ""
            elif agent in backup_keys:
                token = keys[agent] = backup_keys[agent]
                effective[agent] = token
                status = "restored" if existed else "created_from_backup"
                changed = True
            else:
                token = ""
                keys.pop(agent, None)
                status = "removed" if existed else "absent"
                changed = changed or existed
        elif existed and not rotate:
            token = keys[agent]
            effective[agent] = token if apply else ""
            status = "existing"
        elif apply:
            token = keys[agent] = secrets.token_urlsafe(32)
            effective[agent] = token
            status = "rotated" if existed else "created"
            changed = True
        else:
            token = ""
            status = "would_rotate" if existed else "would_create"
        results.append({
            "agent": agent,
            "status": status,
            "key_sha256_16": fingerprint(token) if token else "",
        })

    secrets_changed = False
    secret_text = ""
    if apply and secrets_path is not None:
        secret_text = secrets_path.read_text(encoding="utf-8") if secrets_path.exists() else ""
        current_secrets = parse_env_lines(secret_text)
        for agent in dict.fromkeys(agents):
            var = secret_var_name(agent)
            if agent in keys:
                if current_secrets.get(var) != keys[agent]:
                    secret_text = upsert_env_line(secret_text, var, keys[agent])
                    secrets_changed = True
            elif var in current_secrets:
                secret_text = remove_env_line(secret_text, var)
                secrets_changed = True

    if apply and changed:
        encoded = json.dumps(keys, separators=(",", ":"), ensure_ascii=False)
        backup = atomic_write_private(env_path, upsert_env_line(original_env, KEYS_VAR, encoded), backup=True)
        for item in results:
            item["backup"] = str(backup) if backup else ""
    if apply and secrets_changed and secrets_path is not None:
        atomic_write_private(secrets_path, secret_text, backup=True)
        for item in results:
            item["secrets_synced"] = "true"
    return results, {k: v for k, v in effective.items() if v}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", action="append", required=True, help="agent ID (repeatable)")
    parser.add_argument("--env-file", type=Path, default=Path("/opt/infra-eva-assistant-bot/.env"))
    parser.add_argument("--secrets-file", type=Path, help="optional private key reference dotenv to sync")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--apply", action="store_true", help="persist changes (default: dry-run)")
    parser.add_argument("--rotate", action="store_true", help="replace existing key(s) for the requested agent(s)")
    parser.add_argument("--restore-backup", type=Path, help="restore only the requested agent keys from a backup .env")
    parser.add_argument("--emit-client-config", metavar="AGENT", help="print client dotenv for AGENT on stdout")
    parser.add_argument("--write-client-config", type=Path, help="write client dotenv atomically (0600) to PATH")
    parser.add_argument("--summary-file", type=Path, help="write the secret-free JSON summary atomically (0600) to PATH")
    args = parser.parse_args()

    if (args.emit_client_config or args.write_client_config) and (
        not args.apply or len(set(args.agent)) != 1
        or (args.emit_client_config and args.emit_client_config not in args.agent)
    ):
        print(json.dumps({
            "ok": False,
            "error": "client config output requires --apply and a single matching --agent",
        }))
        return 2
    if args.restore_backup and (not args.apply or args.rotate or args.emit_client_config or args.write_client_config):
        print(json.dumps({"ok": False, "error": "--restore-backup requires --apply and excludes rotate/client output"}))
        return 2

    try:
        results, effective = provision(
            args.env_file, args.agent, url=args.url, apply=args.apply,
            rotate=args.rotate, secrets_path=args.secrets_file, restore_backup=args.restore_backup,
        )
        summary = json.dumps({"ok": True, "applied": args.apply, "agents": results})
        if args.summary_file:
            atomic_write_private(args.summary_file, summary + "\n", backup=False)
        if args.emit_client_config or args.write_client_config:
            agent = args.agent[0]
            token = effective.get(agent)
            if not token:
                raise ValueError(f"no active credential for {agent}")
            if args.emit_client_config:
                sys.stdout.write(format_client_config(agent, token, args.url))
                if not args.summary_file:
                    print(summary, file=sys.stderr)
            else:
                atomic_write_private(args.write_client_config, format_client_config(agent, token, args.url), backup=True)
                if not args.summary_file:
                    print(summary)
            return 0
        if not args.summary_file:
            print(summary)
        return 0
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
