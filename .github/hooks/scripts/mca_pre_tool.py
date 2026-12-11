#!/usr/bin/env python3
"""Fail-closed Local PreToolUse guard; exactly one JSON object on stdout."""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PATH_KEYS = {"path", "filepath", "file", "targetpath", "notebookpath", "uri", "files"}
COMMAND_KEYS = {"command", "cmd", "script", "code"}
LOCKFILES = {".terraform.lock.hcl", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "uv.lock", "poetry.lock", "cargo.lock", "go.sum"}
GIT_READ_SUBCOMMANDS = {"status", "diff", "log", "show", "ls-files", "shortlog", "blame", "describe", "reflog", "whatchanged"}
GIT_VALUE_OPTIONS = {"-C", "--git-dir", "--work-tree", "--namespace", "-c"}
GIT_WRITE_OPTION_NAMES = {
    "--output", "--output-file", "--file", "--index-output", "--patch-output",
    "--format-index-output", "--squash-output", "--result-output", "--filter-output",
}
REDIRECT_OPERATORS = {">>", ">"}
SHELL_CONTROL_TOKENS = {"&&", "||", ";", "|"}


def emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")


def deny(reason: str) -> None:
    emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}})


def values_for_keys(value, keys: set[str]) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = key.replace("_", "").lower()
            if normalized in keys and isinstance(item, str):
                found.append(item)
            elif isinstance(item, (dict, list)):
                found.extend(values_for_keys(item, keys))
    elif isinstance(value, list):
        for item in value:
            found.extend(values_for_keys(item, keys))
    return found


def relative_path(raw: str) -> str | None:
    raw = raw.strip()
    if raw.startswith("file://"):
        raw = raw[7:]
    raw = raw.replace("${workspaceFolder}", str(ROOT))
    if not raw or "\x00" in raw or re.match(r"^[a-z]+://", raw):
        return None
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    try:
        lexical = Path(os.path.abspath(candidate))
        lexical_relative = lexical.relative_to(ROOT)
        current = ROOT
        for part in lexical_relative.parts:
            current = current / part
            if current.is_symlink():
                return None
        return lexical.resolve(strict=False).relative_to(ROOT).as_posix()
    except ValueError:
        return None


def protected_reason(relative: str) -> str | None:
    path = Path(relative)
    lowered = tuple(part.lower() for part in path.parts)
    name = lowered[-1] if lowered else ""
    joined = "/".join(lowered)
    if not relative or relative == ".":
        return "A concrete file inside the repository is required."
    if relative in {"PLAN.md", "STATE.md"}:
        return None
    if ".git" in lowered:
        return "Git metadata is protected."
    if ".clinerules" in lowered or ".instructions.md" in name or name in {"agents.md", "copilot-instructions.md"}:
        return "Governance and instruction files are protected."
    if joined.startswith((".github/workflows/", ".github/hooks/", ".vscode/")):
        return "CI, hooks, and execution settings are protected."
    if "/docs/roadmap/" in "/" + joined or any(part in {"tickets", "ticket", "issues", "spec", "specs", "adr"} for part in lowered):
        return "Specs, tickets, roadmaps, decisions, and ADRs are protected."
    if name.startswith("readme"):
        return "README requirement text is protected from implementation-matching edits."
    if any("hidden" in part and "test" in part for part in lowered):
        return "Hidden tests are protected."
    if name.startswith(".env") or any(part in {"secrets", "secret", "credentials", "private-keys"} for part in lowered):
        return "Environment and secret paths are protected."
    if any(token in name for token in ("credential", "api-key", "id_rsa", "id_ed25519")) or name.endswith((".pem", ".key", ".p12", ".pfx")):
        return "Credential and private-key paths are protected."
    if name in LOCKFILES:
        return "Dependency and provider lockfiles are protected."
    if name.endswith((".tf", ".tfstate", ".tfvars")) or ".terraform" in lowered:
        return "Terraform IaC and state are protected."
    if "/inventory/" in "/" + joined or "/edge-router/" in "/" + joined:
        return "Infrastructure inventory and edge-router configuration are protected."
    if name in {"compose.yml", "compose.yaml", "docker-compose.yml", "docker-compose.yaml"} or name.startswith("docker-compose."):
        return "Deployment Compose files are protected."
    return None


def git_read_only(tokens: list[str]) -> bool:
    """True when every simple command in the chain is a read-only git invocation.

    The token stream is split on unquoted ``&&``, ``||``, ``;`` and ``|`` so a
    chain mixing read-only git with any other command (for example
    ``git status && cp file /tmp/outside``) is not exempted. Within one simple
    command, global options such as ``-C <path>`` are skipped and the first
    non-option token after ``git`` must be a known read-only subcommand; every
    remaining argument is then checked for write-capable options (``--output``,
    ``--file``, ...) in both ``--opt=value`` and ``--opt value`` forms, because
    those options write files outside the repository even on read-only
    subcommands. Anything else (push, commit, checkout, reset, rebase, clean,
    add, ...) is not read-only.
    """
    for segment in split_simple_commands(tokens):
        if "git" not in segment:
            return False
        index = segment.index("git")
        cursor = index + 1
        subcommand_seen = False
        while cursor < len(segment):
            candidate = segment[cursor]
            if candidate.startswith("-"):
                name = candidate.split("=", 1)[0]
                if name in GIT_WRITE_OPTION_NAMES:
                    return False
                if candidate in GIT_VALUE_OPTIONS and "=" not in candidate:
                    cursor += 2
                    continue
                cursor += 1
                continue
            if not subcommand_seen:
                if candidate.lower() not in GIT_READ_SUBCOMMANDS:
                    return False
                subcommand_seen = True
            elif git_write_option_value(segment, cursor):
                return False
            cursor += 1
        if not subcommand_seen:
            return False
    return True


def split_simple_commands(tokens: list[str]) -> list[list[str]]:
    """Split a token stream on unquoted shell control operators.

    ``&&``, ``||``, ``;`` and ``|`` are only treated as separators when they
    arrive as standalone tokens from the quote-preserving tokenizer, so quoted
    or escaped occurrences stay inside their word.
    """
    segments: list[list[str]] = []
    current: list[str] = []
    for token in tokens:
        if token in SHELL_CONTROL_TOKENS:
            segments.append(current)
            current = []
        else:
            current.append(token)
    segments.append(current)
    return [segment for segment in segments if segment]


def git_write_option_value(segment: list[str], index: int) -> bool:
    """True when ``segment[index]`` is the value of a write-capable git option.

    Only options that consume a separate value (``--output``, ``--file``, ...)
    are considered; subcommand names and ordinary arguments return False.
    """
    candidate = segment[index]
    if candidate.startswith("-"):
        return False
    previous = segment[index - 1].split("=", 1)[0] if index > 0 else ""
    return previous.lower() in GIT_WRITE_OPTION_NAMES


def tokenize_shell(command: str) -> list[tuple[str, bool]] | None:
    """Tokenize shell text into (word, quoted) pairs, quote-preserving.

    Unlike ``shlex.split()``, this keeps quoting context: a word that contains
    any quoted or escaped character is marked as quoted so downstream checks can
    treat it as data instead of shell syntax. Unquoted redirection operators are
    split out even when attached to an adjacent word (``echo x>/tmp/outside``),
    while ``>`` inside quotes stays part of the quoted word. Returns None when
    quoting is malformed, so callers fail closed.
    """
    tokens: list[tuple[str, bool]] = []
    current: list[str] = []
    had_quote = False
    index = 0
    length = len(command)

    def flush() -> None:
        nonlocal current, had_quote
        if current:
            tokens.append(("".join(current), had_quote))
        current = []
        had_quote = False

    while index < length:
        char = command[index]
        if char in SHELL_CONTROL_TOKENS and not had_quote:
            flush()
            tokens.append((char, False))
            index += 1
            if char == "|" and index < length and command[index] == "|":
                tokens.append(("|", False))
                index += 1
            elif char == "&" and index < length and command[index] == "&":
                tokens.append(("&", False))
                index += 1
            continue
        if char == "#":
            break
        if char.isspace():
            flush()
            index += 1
            continue
        if char == "\\":
            if index + 1 < length:
                current.append(command[index + 1])
                had_quote = True
                index += 2
                continue
            current.append(char)
            index += 1
            continue
        if char in "'\"":
            quote = char
            index += 1
            while index < length and command[index] != quote:
                current.append(command[index])
                index += 1
            if index >= length:
                return None
            had_quote = True
            index += 1
            continue
        if not had_quote and char in "><":
            flush()
            operator = char
            if index + 1 < length and command[index + 1] == char:
                operator += char
                index += 1
            tokens.append((operator, False))
            index += 1
            continue
        current.append(char)
        index += 1
    flush()
    return tokens


def redirection_targets(tokens: list[tuple[str, bool]]) -> list[tuple[str, str]]:
    """Return (operator, target) pairs for real output redirection operators.

    Only unquoted ``>`` and ``>>`` operator tokens produced by the tokenizer
    count; a quoted or escaped leading ``>`` (for example ``echo "> /tmp/x"``)
    stays inside its word and is data, not redirection. Input-only ``<`` does
    not open a file for writing and is excluded. The target may be attached to
    the operator token (``>/dev/null``, ``x>/tmp/out``) or be the following
    token (``> /tmp/out``). FD-duplication targets such as ``&1`` are skipped
    because they reference another descriptor, not a file.
    """
    found: list[tuple[str, str]] = []
    for index, (token, quoted) in enumerate(tokens):
        if quoted or token not in REDIRECT_OPERATORS:
            continue
        if index + 1 < len(tokens):
            target_token, target_quoted = tokens[index + 1]
            if target_quoted:
                continue
            target = target_token
        else:
            continue
        if not target.startswith("&"):
            found.append((token, target))
    return found


def outside_write_denial(command: str) -> str | None:
    tokens = tokenize_shell(command)
    if tokens is None:
        return "Malformed shell quoting is denied fail closed."
    lowered = command.lower()
    read_only_git = git_read_only([token for token, _ in tokens])
    write_operation = not read_only_git and bool(
        re.search(r"(?:^|[;&|]+\s*|>)(?:cp|mv|install|mkdir|touch|tee|ln|chmod|chown|truncate|dd|git|npm|python3?|node)\b", lowered)
    )
    for operator, target in redirection_targets(tokens):
        if target not in {"/dev/null", "/dev/stdout", "/dev/stderr"} and relative_path(target) is None:
            return "Shell writes outside the repository are forbidden."
    if write_operation:
        for token, _ in tokens:
            clean = token.strip("'\"")
            if clean.startswith(("/", "~/", "../")) and relative_path(clean) is None:
                return "Commands mutating paths outside the repository are forbidden."
    for index, (token, _) in enumerate(tokens):
        name, separator, attached = token.partition("=")
        if name.lower() not in GIT_WRITE_OPTION_NAMES:
            continue
        target = attached if separator else (tokens[index + 1][0] if index + 1 < len(tokens) else None)
        if target and relative_path(target) is None:
            return "Command output outside the repository or through a symlink is forbidden."
    shell_edit = bool(redirection_targets(tokens)) or bool(
        re.search(r"(?:^|[;&|]+\s*)(?:cp|mv|install|tee|truncate|dd|sed\s+-i|perl\s+-i)\b", lowered)
    )
    if shell_edit:
        for raw, _ in tokens:
            relative = relative_path(raw.strip("'\""))
            if relative and protected_reason(relative):
                return f"Shell edit to protected path denied: {relative}"
    return None


def command_denial(command: str) -> str | None:
    variants = {command.lower()}
    try:
        variants.add(" ".join(shlex.split(command)).lower())
    except ValueError:
        return "Malformed shell quoting is denied fail closed."
    variants.add(re.sub(r"\\([a-z])", r"\1", command.lower()))
    checks = [
        (r"\brm\s+[^;&|]*-[a-z]*r[a-z]*f|\brm\s+[^;&|]*-[a-z]*f[a-z]*r", "Recursive/forced removal is forbidden."),
        (r"\bgit\b[^;&|]*\bpush\b", "Git push and PR publication are forbidden."),
        (r"\bgit\b[^;&|]*\breset\b[^;&|]*--hard", "Hard Git reset is forbidden."),
        (r"\bgit\b[^;&|]*\brebase\b", "Git rebase and history rewrite are forbidden."),
        (r"\bgit\b[^;&|]*\bclean\b", "Git clean is forbidden."),
        (r"\bgit\b[^;&|]*(?:--force|--force-with-lease|\s-f)(?:\s|$)", "Forced Git operations are forbidden."),
        (r"\bsudo\b", "Privilege escalation is forbidden."),
        (r"\b(?:curl|wget)\b[^|]*\|\s*(?:sudo\s+)?(?:ba|z|k)?sh\b", "Piping network content into a shell is forbidden."),
        (r"\b(?:base64|xxd)\b[^|]*\||\b(?:eval|exec)\b|\$\(|`", "Encoded, substituted, or dynamic shell execution is forbidden."),
        (r"\b(?:ba|z|k)?sh\s+-c\b|\bpython3?\s+-c\b|\bnode\s+-e\b|\bperl\s+-e\b", "Nested interpreters and inline dynamic code are forbidden."),
        (r"\bterraform\b[^;&|]*\b(?:apply|destroy)\b|\bmake\b[^;&|]*\bdeploy-all\b", "Infrastructure mutation is forbidden."),
        (r"\bllama-server\b|\bllama\.cpp\b|\blaunchctl\b|\b(?:pkill|killall|systemctl)\b[^;&|]*\bllama", "The llama-server process and launch configuration are untouchable."),
    ]
    for variant in variants:
        for pattern, reason in checks:
            if re.search(pattern, variant):
                return reason
    return outside_write_denial(command)


def review_command_allowed(command: str) -> bool:
    if re.search(r"&&|\|\||[;|`$><]", command):
        return False
    if re.search(r"(?:^|\s)(?:-o\b|--output(?:-file)?\b|--exec\b|--upload-pack\b)", command, re.IGNORECASE):
        return False
    patterns = [
        r"python3?\s+-m\s+(?:unittest|pytest)\b", r"pytest\b",
        r"npm\s+(?:test|run\s+test)\b", r"terraform\s+(?:-chdir=\S+\s+)?fmt\s+-check\b",
        r"bash\s+-n\b", r"git\s+(?:status|diff|log|show)\b",
    ]
    return any(re.match(r"^\s*" + pattern, command, re.IGNORECASE) for pattern in patterns)


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--mode", choices=("global", "planner", "implementer", "reviewer"), default="global")
    args = parser.parse_args()
    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict) or not isinstance(event.get("tool_name"), str) or not isinstance(event.get("tool_input"), dict):
            raise ValueError("Local PreToolUse requires tool_name and object tool_input")
        if event.get("hook_event_name", "PreToolUse") != "PreToolUse":
            raise ValueError("Unexpected hook event")
    except Exception as exc:
        print(f"mca_pre_tool: {type(exc).__name__}: {exc}", file=sys.stderr)
        deny("Malformed Local PreToolUse input; denied fail closed.")
        return

    tool = event["tool_name"].lower()
    tool_input = event["tool_input"]
    is_edit = any(marker in tool for marker in ("edit", "createfile", "createdirectory", "write", "replace", "delete"))
    is_execute = any(marker in tool for marker in ("execute", "terminal", "shell", "bash"))
    paths = values_for_keys(tool_input, PATH_KEYS)
    commands = values_for_keys(tool_input, COMMAND_KEYS)

    if is_edit:
        if args.mode == "reviewer":
            deny("Reviewer is read-only; edits are forbidden.")
            return
        if not paths:
            deny("Edit target missing; denied fail closed.")
            return
        for raw in paths:
            relative = relative_path(raw)
            if relative is None:
                deny(f"Edit outside the repository or invalid target denied: {raw[:120]}")
                return
            if args.mode == "planner" and relative not in {"PLAN.md", "STATE.md"}:
                deny(f"Planner may edit only PLAN.md and STATE.md: {relative}")
                return
            reason = protected_reason(relative)
            if reason:
                deny(f"{reason} Target: {relative}")
                return
        if args.mode == "implementer" and not (ROOT / "PLAN.md").is_file():
            deny("Implementer requires an approved PLAN.md before editing.")
            return

    if is_execute:
        for command in commands:
            reason = command_denial(command)
            if reason:
                deny(reason)
                return
            if args.mode == "reviewer" and not review_command_allowed(command):
                deny("Reviewer terminal access is limited to visible tests and read-only Git status/diff/log/show.")
                return
        if args.mode == "reviewer" and "runinterminal" in tool and not commands:
            deny("Reviewer terminal command is required.")
            return
    emit({})


if __name__ == "__main__":
    main()
