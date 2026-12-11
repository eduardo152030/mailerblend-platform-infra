#!/usr/bin/env python3
"""Load scoped Outline credentials from the private WSL store without exposing secrets."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from urllib.parse import urlsplit

DEFAULT_ENV = Path.home() / ".config" / "knowledge-platform" / "agent.env"
REQUIRED_KEYS = ("OUTLINE_URL", "OUTLINE_API_TOKEN")
KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")


def validate_url(value):
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.netloc or parts.username or parts.password:
        raise ValueError("OUTLINE_URL must be an HTTPS origin without embedded credentials")
    return value.rstrip("/")


def parse_env(text):
    values = {}
    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            raise ValueError(f"Invalid assignment at line {line_number}")
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not KEY_PATTERN.match(key):
            raise ValueError(f"Invalid variable name at line {line_number}")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key] = value
    return values


def load_secure_env(path):
    path = Path(path).expanduser()
    if path.is_symlink():
        raise ValueError(f"Refusing symlink credential file: {path}")
    try:
        info = path.stat()
    except FileNotFoundError as exc:
        raise ValueError(f"Credential file not found: {path}") from exc
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Credential path is not a regular file: {path}")
    if info.st_uid != os.getuid():
        raise ValueError(f"Credential file is not owned by the current user: {path}")
    if stat.S_IMODE(info.st_mode) != 0o600:
        raise ValueError(f"Credential file must have mode 0600: {path}")
    parent = path.parent
    if parent != Path("/"):
        parent_info = parent.stat()
        if parent_info.st_uid == os.getuid() and stat.S_IMODE(parent_info.st_mode) & 0o077:
            raise ValueError(f"Credential directory must not grant group/other access: {parent}")

    values = parse_env(path.read_text(encoding="utf-8"))
    missing = [key for key in REQUIRED_KEYS if not values.get(key)]
    if missing:
        raise ValueError("Missing required variables: " + ", ".join(missing))
    values["OUTLINE_URL"] = validate_url(values["OUTLINE_URL"])
    return values


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="Validate private store and print a redacted summary")
    check.add_argument("--file", type=Path, default=DEFAULT_ENV)
    run = sub.add_parser("run", help="Run a command with OUTLINE_URL and OUTLINE_API_TOKEN injected")
    run.add_argument("--file", type=Path, default=DEFAULT_ENV)
    run.add_argument("child", nargs=argparse.REMAINDER)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        values = load_secure_env(args.file)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None

    if args.command == "check":
        print(json.dumps({
            "status": "OK",
            "file": str(args.file.expanduser()),
            "mode": "0600",
            "outline_url": values["OUTLINE_URL"],
            "token_configured": True,
        }, ensure_ascii=False))
        return 0

    child = list(args.child)
    if child and child[0] == "--":
        child = child[1:]
    if not child:
        raise SystemExit("Usage: agent_env.py run [--file PATH] -- COMMAND [ARGS...]")
    env = os.environ.copy()
    env.pop("KNOWLEDGE_AGENT_ENV", None)
    for key in REQUIRED_KEYS:
        env[key] = values[key]
    completed = subprocess.run(child, env=env, check=False)
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
