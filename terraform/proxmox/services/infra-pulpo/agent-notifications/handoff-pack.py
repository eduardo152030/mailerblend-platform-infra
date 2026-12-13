#!/usr/bin/env python3
"""Deterministic compact engineering handoff pack (issue #364).

Builds a bounded JSON handoff from existing Git + plan intent evidence with
zero LLM/commercial inference calls. Token counts are deterministic estimates
(UTF-8 bytes / 4), never provider billing telemetry.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import intent as intent_lib  # noqa: E402

MAX_PACK_BYTES = 16_384


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True, capture_output=True, text=True, timeout=15,
    )
    return result.stdout.strip()


def estimate_tokens(text: str) -> int:
    """Deterministic size proxy (~4 UTF-8 bytes/token); not billing telemetry."""
    return math.ceil(len(text.encode("utf-8")) / 4)


def build_pack(repo: Path, base: str, head: str, plan: Path | None, max_lines: int) -> dict:
    resolved_head = git(repo, "rev-parse", head)
    resolved_base = git(repo, "merge-base", base, resolved_head)
    commits = git(repo, "log", "--oneline", f"{resolved_base}..{resolved_head}").splitlines()
    stat_lines = git(repo, "diff", "--stat", resolved_base, resolved_head).splitlines()
    status_lines = git(repo, "status", "--short").splitlines()
    truncated = False
    if len(commits) > max_lines:
        commits, truncated = commits[:max_lines], True
    if len(stat_lines) > max_lines:
        stat_lines, truncated = stat_lines[:max_lines] + ["... (stat truncated)"], True

    intent_summary = None
    if plan is not None:
        data = intent_lib.load_intent(plan)
        intent_summary = {
            "task_id": data.get("task_id"),
            "current_agent": data.get("current_agent"),
            "work_status": data.get("work_status"),
            "notification_status": data.get("notification_status"),
            "pending_events": [
                ev for ev in data.get("events", [])
                if intent_lib.notification_action(data, ev) == "SEND"
            ],
        }

    pack = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generator": "handoff-pack/1 (deterministic, 0 commercial LLM calls)",
        "repo": git(repo, "rev-parse", "--show-toplevel"),
        "base_sha": resolved_base,
        "head_sha": resolved_head,
        "branch": git(repo, "branch", "--show-current"),
        "commits": commits,
        "diff_stat": stat_lines,
        "working_tree": status_lines[:max_lines],
        "truncated": truncated or len(status_lines) > max_lines,
        "notification_intent": intent_summary,
    }
    raw = json.dumps(pack, ensure_ascii=False, separators=(",", ":"))
    pack["metrics"] = {
        "pack_bytes": len(raw.encode("utf-8")),
        "estimated_tokens_bytes_div_4": estimate_tokens(raw),
        "commercial_llm_calls": 0,
        "provider_billing_tokens": None,
        "provider_billing_note": "Kimi CLI stream-json reports token counters as null; no billed savings percentage claimed.",
    }
    if len(raw.encode("utf-8")) > MAX_PACK_BYTES:
        pack["commits"] = pack["commits"][:10]
        pack["diff_stat"] = pack["diff_stat"][:20]
        pack["truncated"] = True
    return pack


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--max-lines", type=int, default=30)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        pack = build_pack(args.repo.resolve(), args.base, args.head, args.plan, args.max_lines)
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2
    rendered = json.dumps(pack, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
