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


def _clip_lines(lines: list[str], max_lines: int, max_line_chars: int = 200) -> tuple[list[str], bool]:
    truncated = len(lines) > max_lines or any(len(line) > max_line_chars for line in lines)
    clipped = [line[:max_line_chars] for line in lines[:max_lines]]
    if len(lines) > max_lines:
        clipped.append("... (truncated)")
    return clipped, truncated


def build_pack(repo: Path, base: str, head: str, plan: Path | None, max_lines: int) -> dict:
    resolved_head = git(repo, "rev-parse", head)
    resolved_base = git(repo, "merge-base", base, resolved_head)
    commits, c_trunc = _clip_lines(
        git(repo, "log", "--oneline", f"{resolved_base}..{resolved_head}").splitlines(), max_lines
    )
    stat_lines, s_trunc = _clip_lines(
        git(repo, "diff", "--stat", resolved_base, resolved_head).splitlines(), max_lines
    )
    status_lines, w_trunc = _clip_lines(git(repo, "status", "--short").splitlines(), max_lines)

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
        "working_tree": status_lines,
        "truncated": c_trunc or s_trunc or w_trunc,
        "notification_intent": intent_summary,
    }
    for key in ("commits", "diff_stat", "working_tree"):
        while pack[key] and len(json.dumps(pack, ensure_ascii=False).encode("utf-8")) > MAX_PACK_BYTES - 512:
            if len(pack[key]) == 1:
                # Last element: clear it to guarantee termination.
                pack[key] = []
            else:
                pack[key] = pack[key][: max(1, len(pack[key]) // 2)]
            pack["truncated"] = True

    # Check if notification_intent fits before adding metrics
    current_size = len(json.dumps(pack, ensure_ascii=False).encode("utf-8"))
    if current_size > MAX_PACK_BYTES:
        raise ValueError(
            f"notification_intent obligations exceed {MAX_PACK_BYTES} bytes limit "
            f"(current size: {current_size} bytes); cannot emit incomplete pack"
        )

    pack["metrics"] = {
        "pack_bytes": 0,
        "estimated_tokens_bytes_div_4": 0,
        "commercial_llm_calls": 0,
        "provider_billing_tokens": None,
        "provider_billing_note": "Kimi CLI stream-json reports token counters as null; no billed savings percentage claimed.",
    }
    for _ in range(4):
        raw = json.dumps(pack, ensure_ascii=False, separators=(",", ":"))
        size = len(raw.encode("utf-8"))
        tokens = estimate_tokens(raw)
        if pack["metrics"]["pack_bytes"] == size and pack["metrics"]["estimated_tokens_bytes_div_4"] == tokens:
            break
        pack["metrics"]["pack_bytes"] = size
        pack["metrics"]["estimated_tokens_bytes_div_4"] = tokens
    final_raw = json.dumps(pack, ensure_ascii=False, separators=(",", ":"))
    if len(final_raw.encode("utf-8")) > MAX_PACK_BYTES:
        raise ValueError(f"notification_intent obligations exceed {MAX_PACK_BYTES} bytes limit")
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
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 4
    except (subprocess.SubprocessError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2
    rendered = json.dumps(pack, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
