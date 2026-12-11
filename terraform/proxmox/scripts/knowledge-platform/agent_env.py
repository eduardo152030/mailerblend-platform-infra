#!/usr/bin/env python3
"""Load scoped Outline credentials from the private WSL store without exposing secrets."""
import argparse
import errno
import ipaddress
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
DNS_LABEL = re.compile(r"^(?!-)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
CUSTODY_MODE = 0o700
FILE_MODE = 0o600


def validate_url(value):
    """Accept only a strict HTTPS origin and normalize it to ``https://host[:port]``.

    Error messages never echo the supplied value because it may embed credentials.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("OUTLINE_URL must be an HTTPS origin without embedded credentials")
    try:
        parts = urlsplit(value)
    except ValueError:
        raise ValueError("OUTLINE_URL must be a valid HTTPS origin") from None
    if parts.scheme != "https":
        raise ValueError("OUTLINE_URL must use the https scheme (HTTPS origin only)")
    if parts.username is not None or parts.password is not None:
        raise ValueError("OUTLINE_URL must not embed credentials")
    try:
        host, port = _split_netloc(parts.netloc)
    except ValueError as exc:
        raise ValueError(str(exc)) from None
    if parts.path not in ("", "/"):
        raise ValueError("OUTLINE_URL must be an origin without a path")
    if parts.query or parts.fragment:
        raise ValueError("OUTLINE_URL must not carry a query or fragment")
    return f"https://{host}" + (f":{port}" if port is not None else "")


def _split_netloc(netloc):
    try:
        host, port = netloc.rsplit(":", 1)
    except ValueError:
        host, port = netloc, None
    if "[" in host or "]" in host:
        raise ValueError("OUTLINE_URL must use a DNS hostname or an IPv4/IPv6 literal")
    if not host:
        raise ValueError("OUTLINE_URL must include a valid hostname")
    if any(character.isspace() for character in netloc):
        raise ValueError("OUTLINE_URL must not contain whitespace")
    _validate_hostname(host)
    if port is None:
        return host.lower(), None
    if not port.isdigit():
        raise ValueError("OUTLINE_URL must declare a numeric port between 1 and 65535")
    number = int(port)
    if not 1 <= number <= 65535:
        raise ValueError("OUTLINE_URL must declare a numeric port between 1 and 65535")
    return host.lower(), number


def _validate_hostname(host):
    if "_" in host:
        raise ValueError("OUTLINE_URL hostname must not contain underscores")
    try:
        ipaddress.ip_address(host)
        return
    except ValueError:
        pass
    labels = host.split(".")
    if len(labels) < 1 or len(host) > 253:
        raise ValueError("OUTLINE_URL must include a valid hostname")
    for label in labels:
        if not DNS_LABEL.match(label):
            raise ValueError("OUTLINE_URL must include a valid hostname")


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


def _check_custody_directory(fd, label):
    info = os.fstat(fd)
    if info.st_uid != os.getuid():
        raise ValueError(f"Credential directory is not owned by the current user: {label}")
    if stat.S_IMODE(info.st_mode) != CUSTODY_MODE:
        raise ValueError(
            f"Credential directory must have mode 0700 and belong to the current user: {label}"
        )


def _read_secure_env(directory_fd, name, label):
    """Open, verify and read the credential file relative to its verified directory."""
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
    except FileNotFoundError as exc:
        raise ValueError(f"Credential file not found: {label}") from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError(f"Refusing symlink credential file: {label}") from None
        raise ValueError(f"Cannot open credential file safely: {label}") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"Credential path is not a regular file: {label}")
        if info.st_uid != os.getuid():
            raise ValueError(f"Credential file is not owned by the current user: {label}")
        if stat.S_IMODE(info.st_mode) != FILE_MODE:
            raise ValueError(f"Credential file must have mode 0600: {label}")
        chunks = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks).decode("utf-8")


def load_secure_env(path):
    path = Path(path).expanduser()
    label = str(path.parent)
    try:
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except FileNotFoundError as exc:
        raise ValueError(f"Credential directory not found: {label}") from exc
    except OSError:
        raise ValueError(f"Cannot open credential directory (symlink or inaccessible path): {label}") from None
    try:
        _check_custody_directory(directory_fd, label)
        text = _read_secure_env(directory_fd, path.name, str(path))
    finally:
        os.close(directory_fd)
    values = parse_env(text)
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