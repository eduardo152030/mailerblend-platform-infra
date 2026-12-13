#!/usr/bin/env python3
"""Verify the local Codex CLI version and default model (PO decision D-090).

Reference runtime: codex-cli >= 0.177.4 with model = "gpt-6.3-astra".
Reads only `codex --version` and the top-level `model` key of config.toml;
never reads or prints auth.json or credentials.

Exit codes: 0 = OK, 1 = version/model mismatch, 2 = usage or environment error.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REQUIRED_MODEL = "gpt-6.3-astra"
MIN_CLI_VERSION = (0, 177, 4)
VERSION_RE = re.compile(r"\b(\d+)\.(\d+)\.(\d+)\b")
MODEL_RE = re.compile(r'^\s*model\s*=\s*"([^"]+)"', re.MULTILINE)


def parse_version(output: str) -> tuple[int, int, int] | None:
    match = VERSION_RE.search(output)
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def read_configured_model(config_path: Path) -> str | None:
    """Extract the top-level `model` key before any [section] header (Python 3.10+ safe)."""
    try:
        text = config_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    top_level = re.split(r"^\s*\[", text, maxsplit=1, flags=re.MULTILINE)[0]
    match = MODEL_RE.search(top_level)
    return match.group(1) if match else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exact", action="store_true", help="Require exactly version 0.177.4")
    parser.add_argument("--codex-bin", default="codex", help="Codex executable (default: codex from PATH)")
    parser.add_argument("--config", type=Path, default=None, help="Path to Codex config.toml")
    args = parser.parse_args(argv)

    codex_bin = shutil.which(args.codex_bin) if "/" not in args.codex_bin else args.codex_bin
    if not codex_bin:
        print(f"Error: Codex CLI '{args.codex_bin}' not found in PATH", file=sys.stderr)
        return 2
    config_path = args.config or (
        Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
    )

    try:
        proc = subprocess.run([codex_bin, "--version"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Error: cannot execute codex --version: {exc}", file=sys.stderr)
        return 2
    if proc.returncode != 0:
        print(f"Error: codex --version failed: {proc.stderr.strip()[:200]}", file=sys.stderr)
        return 2

    version = parse_version(proc.stdout)
    model = read_configured_model(config_path)
    if version is None or model is None:
        print(
            f"Error: could not parse version={proc.stdout.strip()!r} or model from {config_path}",
            file=sys.stderr,
        )
        return 2

    min_ok = version >= MIN_CLI_VERSION
    exact_ok = (version == MIN_CLI_VERSION) if args.exact else True
    model_ok = model == REQUIRED_MODEL
    status = "OK" if (min_ok and exact_ok and model_ok) else "MISMATCH"
    print(
        f"{status}: codex-cli={'.'.join(map(str, version))} "
        f"(required {'==' if args.exact else '>='}0.177.4), model={model!r} (required {REQUIRED_MODEL!r})"
    )
    if not (min_ok and exact_ok and model_ok):
        if not min_ok or not exact_ok:
            print("Fix: npm install -g @openai/codex@0.177.4", file=sys.stderr)
        if not model_ok:
            print(f'Fix: set model = "{REQUIRED_MODEL}" at the top of {config_path}', file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
