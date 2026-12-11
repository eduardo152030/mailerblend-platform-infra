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
GIT_SUBCOMMANDS_WITH_WRITE_OPTIONS = {"diff", "log", "show", "format-patch"}
REDIRECT_OPERATORS = {">>", ">"}
SHELL_CONTROL_TOKENS = {"&&", "||", ";", "|", "\n"}
ENV_ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
WRITER_COMMANDS = {"cp", "mv", "install", "mkdir", "touch", "tee", "ln", "chmod", "chown", "truncate", "dd"}
OUTPUT_OPTION_TARGETS = {
    "curl": {"-o", "--output"},
    "wget": {"-O", "-o", "--output-document", "--output-file"},
}
GENERIC_OUTPUT_OPTION_NAMES = GIT_WRITE_OPTION_NAMES - {"--file"}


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


def git_executable_index(segment: list[tuple[str, bool]]) -> int | None:
    """Return the index of the ``git`` executable token in a simple command.

    Only an unquoted ``git`` word at the executable position counts: leading
    ``NAME=value`` environment assignments are skipped, and a quoted or escaped
    ``"git"`` is data (an argument to another command), not the git program.
    A ``git`` token anywhere else in the segment (for example ``echo git
    status``) never classifies as a git invocation.
    """
    cursor = 0
    while cursor < len(segment):
        word, quoted = segment[cursor]
        if not quoted and ENV_ASSIGNMENT_RE.match(word):
            cursor += 1
            continue
        if not quoted and word == "git":
            return cursor
        return None
    return None


def classify_git_segment(segment: list[tuple[str, bool]]) -> str | None:
    """Classify one simple command segment as a read-only git invocation.

    Returns ``"read_only"``, ``"write_option"``, or ``None`` (not a git
    invocation, or a mutating subcommand such as push/commit/reset). Only an
    unquoted ``git`` executable token at the command position (after any
    leading environment assignments) classifies; within the segment, global
    options such as ``-C <path>`` are skipped and the first non-option token
    after ``git`` must be a known read-only subcommand; every remaining
    argument is then checked for write-capable options (``--output``,
    ``--file``, ...) in both ``--opt=value`` and ``--opt value`` forms, but
    only options that actually write through that subcommand are treated as
    writes.
    """
    index = git_executable_index(segment)
    if index is None:
        return None
    cursor = index + 1
    subcommand_seen = False
    subcommand = ""
    while cursor < len(segment):
        candidate, _ = segment[cursor]
        if candidate.startswith("-"):
            name = candidate.split("=", 1)[0].lower()
            if subcommand and name in git_write_options_for_subcommand(subcommand):
                return "write_option"
            if candidate in GIT_VALUE_OPTIONS and "=" not in candidate:
                cursor += 2
                continue
            cursor += 1
            continue
        if not subcommand_seen:
            if candidate.lower() not in GIT_READ_SUBCOMMANDS:
                return None
            subcommand = candidate.lower()
            subcommand_seen = True
        elif git_write_option_value(segment, cursor, subcommand):
            return "write_option"
        cursor += 1
    if not subcommand_seen:
        return None
    return "read_only"


def git_read_only(tokens: list[tuple[str, bool]]) -> bool:
    """True when every simple command in the chain is a read-only git invocation.

    The token stream is split on unquoted ``&&``, ``||``, ``;`` and ``|`` so a
    chain mixing read-only git with any other command (for example
    ``git status && cp file /tmp/outside``) is not exempted.
    """
    for segment in split_simple_commands(tokens):
        if classify_git_segment(segment) != "read_only":
            return False
    return True


def git_write_option_segments(tokens: list[tuple[str, bool]]) -> list[list[tuple[str, bool]]]:
    """Return the simple-command segments that are git invocations writing
    through write-capable options (``--output``, ``--file``, ...)."""
    return [segment for segment in split_simple_commands(tokens) if classify_git_segment(segment) == "write_option"]


def git_value_option_targets(segment: list[tuple[str, bool]]) -> set[str]:
    """Return the path values consumed by git global value options.

    ``git -C <path>``, ``--git-dir=<path>`` and friends take a filesystem path
    that is not an output destination; those values are returned so callers can
    skip them when scanning for outside-repository write targets. Only values
    at the exact argument position consumed by the option count, and only for
    segments whose executable is ``git``.
    """
    targets: set[str] = set()
    if git_executable_index(segment) is None:
        return targets
    cursor = 0
    while cursor < len(segment):
        candidate, _ = segment[cursor]
        if candidate.startswith("-") and candidate in GIT_VALUE_OPTIONS:
            _, separator, attached = candidate.partition("=")
            if separator:
                targets.add(attached)
            elif cursor + 1 < len(segment):
                targets.add(segment[cursor + 1][0])
                cursor += 1
        cursor += 1
    return targets


def git_segments(tokens: list[tuple[str, bool]]) -> list[list[tuple[str, bool]]]:
    """Return the simple-command segments whose executable word is ``git``."""
    return [segment for segment in split_simple_commands(tokens) if git_executable_index(segment) is not None]


def git_effective_directory(segment: list[tuple[str, bool]]) -> str | None:
    """Return the directory a git invocation resolves relative paths from.

    ``git -C <path>`` (and its attached ``-C<path>`` form) makes Git resolve
    relative paths — including ``--output=rel.patch`` destinations — against
    ``<path>``, not the repository root. ``--git-dir`` only relocates the git
    database and does not change output resolution, so it is not considered
    here. The value is returned only for segments whose executable is ``git``;
    when no ``-C`` option is present, or several conflicting ones are given,
    None means "the repository root".
    """
    if git_executable_index(segment) is None:
        return None
    directory: str | None = None
    cursor = 0
    while cursor < len(segment):
        candidate, _ = segment[cursor]
        if candidate.startswith("-"):
            name, separator, attached = candidate.partition("=")
            if name == "-C":
                value = attached if separator else (segment[cursor + 1][0] if cursor + 1 < len(segment) else None)
                if value is None:
                    return None
                if directory is not None and directory != value:
                    return None
                directory = value
                if not separator:
                    cursor += 1
            elif candidate.startswith("-C") and len(candidate) > 2:
                value = candidate[2:]
                if directory is not None and directory != value:
                    return None
                directory = value
            elif candidate in GIT_VALUE_OPTIONS and "=" not in candidate:
                cursor += 1
        cursor += 1
    return directory


def split_simple_commands(tokens: list[tuple[str, bool]]) -> list[list[tuple[str, bool]]]:
    """Split a token stream on unquoted shell control operators and newlines.

    ``&&``, ``||``, ``;``, ``|`` and newline tokens are only treated as
    separators when they arrive as standalone tokens from the quote-preserving
    tokenizer, so quoted or escaped occurrences stay inside their word. An
    unquoted newline ends a simple command exactly like ``;`` does, so each
    line of a multi-line input is classified independently (a read-only git
    line followed by a writer line is not exempted).
    """
    segments: list[list[tuple[str, bool]]] = []
    current: list[tuple[str, bool]] = []
    for token in tokens:
        if not token[1] and token[0] in SHELL_CONTROL_TOKENS:
            segments.append(current)
            current = []
        else:
            current.append(token)
    segments.append(current)
    return [segment for segment in segments if segment]


def git_write_option_value(segment: list[tuple[str, bool]], index: int, subcommand: str = "") -> bool:
    """True when ``segment[index]`` is the value of a write-capable git option.

    Only options that consume a separate value (``--output``, ``--file``, ...)
    are considered; subcommand names and ordinary arguments return False.
    When ``subcommand`` is given, only options that actually write through them
    for that subcommand are checked (e.g. ``--file`` is an input option for
    ``gawk`` but a write option for ``git diff``).
    """
    candidate = segment[index][0]
    if candidate.startswith("-"):
        return False
    previous = segment[index - 1][0].split("=", 1)[0] if index > 0 else ""
    if previous.lower() not in GIT_WRITE_OPTION_NAMES:
        return False
    if subcommand and previous.lower() not in git_write_options_for_subcommand(subcommand):
        return False
    return True


def git_write_options_for_subcommand(subcommand: str) -> set[str]:
    """Return the write-capable option names that apply to a git subcommand.

    Not all write-capable options apply to every subcommand. For example,
    ``--file`` is an input option for some tools but a write option for
    ``git diff``. This function returns the subset of GIT_WRITE_OPTION_NAMES
    that actually write output for the given subcommand.
    """
    if subcommand in {"diff", "show", "format-patch"}:
        return {"--output", "--output-file", "--patch-output", "--file"}
    if subcommand == "log":
        return {"--output", "--output-file", "--file"}
    if subcommand in {"status", "ls-files", "shortlog", "blame", "describe", "reflog", "whatchanged"}:
        return {"--output", "--output-file", "--file"}
    return GIT_WRITE_OPTION_NAMES


def tokenize_shell(command: str) -> list[tuple[str, bool]] | None:
    """Tokenize shell text into (word, quoted) pairs, quote-preserving.

    Unlike ``shlex.split()``, this keeps quoting context: a word that contains
    any quoted or escaped character is marked as quoted so downstream checks can
    treat it as data instead of shell syntax. Unquoted redirection and control
    operators are split out even when attached to an adjacent word
    (``echo x>/tmp/outside``, ``"foo">/tmp/out``), while operators inside quotes
    stay part of the quoted word. A ``#`` only starts a comment at a word
    boundary (start of a token after whitespace, operator, or beginning of
    input); an unquoted ``#`` mid-word (``file#1``, ``--format=%h#``) is part
    of the word, matching POSIX shell behavior. Inside double quotes, ``\\"``
    and ``\\\\`` are escape sequences; inside single quotes every character is
    literal. Returns None when quoting is malformed, so callers fail closed.
    """
    tokens: list[tuple[str, bool]] = []
    current: list[str] = []
    had_quote = False
    at_word_start = True
    in_single_quote = False
    in_double_quote = False
    index = 0
    length = len(command)

    def flush() -> None:
        nonlocal current, had_quote, at_word_start
        if current:
            tokens.append(("".join(current), had_quote))
        current = []
        had_quote = False
        at_word_start = False

    while index < length:
        char = command[index]

        if in_single_quote:
            if char == "'":
                in_single_quote = False
            else:
                current.append(char)
            index += 1
            continue

        if char == "\\" and not in_double_quote:
            if index + 1 < length:
                current.append(command[index + 1])
                had_quote = True
                at_word_start = False
                index += 2
                continue
            current.append(char)
            index += 1
            continue

        if char == "\\" and in_double_quote:
            if index + 1 < length and command[index + 1] in ('"', "\\"):
                current.append(command[index + 1])
                index += 2
                continue
            current.append(char)
            index += 1
            continue

        if char == '"' and not in_double_quote:
            in_double_quote = True
            had_quote = True
            at_word_start = False
            index += 1
            continue

        if char == '"' and in_double_quote:
            in_double_quote = False
            index += 1
            continue

        if char == "'" and not in_single_quote:
            in_single_quote = True
            had_quote = True
            at_word_start = False
            index += 1
            continue

        if in_double_quote:
            current.append(char)
            index += 1
            continue

        if char == "\n":
            flush()
            tokens.append(("\n", False))
            at_word_start = True
            index += 1
            continue

        if char.isspace():
            flush()
            at_word_start = True
            index += 1
            continue

        if char == "#" and at_word_start:
            while index < length and command[index] != "\n":
                index += 1
            if index < length:
                flush()
                tokens.append(("\n", False))
                at_word_start = True
                index += 1
            continue

        if char in "><|;&":
            operator = char
            if index + 1 < length and command[index + 1] == char:
                operator += char
                index += 1
            flush()
            tokens.append((operator, False))
            at_word_start = True
            index += 1
            continue

        current.append(char)
        at_word_start = False
        index += 1

    flush()
    if in_single_quote or in_double_quote:
        return None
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

    Quote metadata on the target only decides whether the operator itself is
    syntax; the destination path is always validated regardless of quoting
    (``echo x > "/tmp/outside"`` is still a real redirection to an outside
    path and must be denied).
    """
    found: list[tuple[str, str]] = []
    for index, (token, quoted) in enumerate(tokens):
        if quoted or token not in REDIRECT_OPERATORS:
            continue
        if index + 1 < len(tokens):
            target_token, _ = tokens[index + 1]
            target = target_token
        else:
            continue
        if not target.startswith("&"):
            found.append((token, target))
    return found


def segment_executable(segment: list[tuple[str, bool]]) -> str:
    """Return the executable word of a simple command, after env assignments."""
    for word, quoted in segment:
        if not quoted and ENV_ASSIGNMENT_RE.match(word):
            continue
        return word
    return ""


def writer_path_positions(segment: list[tuple[str, bool]]) -> set[int]:
    """Return argument positions of a mutating command that consume paths.

    For verified read-only git invocations the value-option positions (``-C``,
    ``--git-dir=<path>``, ...) are excluded so their path arguments are not
    treated as write targets; every other position is a potential output path.
    Only genuinely mutating commands (writer tools, npm/python/node, and git
    subcommands that are not read-only) contribute positions.
    """
    executable = segment_executable(segment)
    if executable in WRITER_COMMANDS or executable in {"npm", "python", "python3", "node"}:
        return set(range(1, len(segment)))
    if executable == "git":
        classification = classify_git_segment(segment)
        if classification == "read_only":
            value_positions = {
                index + 1
                for index, (word, _) in enumerate(segment)
                if word.startswith("-") and word in GIT_VALUE_OPTIONS
            }
            return set(range(1, len(segment))) - value_positions
        if classification is None:
            return set(range(1, len(segment)))
    return set()


def output_option_denial(segment: list[tuple[str, bool]]) -> str | None:
    """Deny output options that write outside the repository.

    Covers ``curl -o/--output``, ``wget -O/-o/--output-document`` and friends
    in both ``--opt=value`` and ``--opt value`` forms, plus generic attached
    ``--output=...``/``--output-file=...`` destinations for ANY command (for
    example ``sort data --output=/tmp/outside``). Short flags are matched
    case-sensitively because their meaning depends on the letter's case:
    ``curl -O`` downloads to the remote filename in the current directory and
    takes no separate destination, while ``curl -o <path>`` does. Input-only
    options such as ``gawk --file`` are not output options and stay allowed.
    """
    executable = segment_executable(segment)
    options = OUTPUT_OPTION_TARGETS.get(executable)
    for index, (word, _) in enumerate(segment):
        name, separator, attached = word.partition("=")
        if options:
            matched = False
            for option in options:
                if option.startswith("--"):
                    if name == option:
                        matched = True
                        break
                elif word == option:
                    matched = True
                    break
            if not matched:
                continue
        else:
            if executable == "git" or name not in GENERIC_OUTPUT_OPTION_NAMES:
                continue
            if not separator:
                continue
        target = attached if separator else (segment[index + 1][0] if index + 1 < len(segment) else None)
        if target and relative_path(target) is None:
            return "Command output outside the repository or through a symlink is forbidden."
    return None


def git_output_segment_denial(segment: list[tuple[str, bool]]) -> str | None:
    """Deny git write-option destinations that resolve outside the repository.

    Git resolves relative ``--output``/``--file`` destinations against its
    effective directory: ``git -C <dir> diff --output=rel.patch`` writes
    ``<dir>/rel.patch``, not ``ROOT/rel.patch``. The effective ``-C`` directory
    must itself be inside the repository/worktree for an output-writing
    invocation; a relative ``--output`` with ``-C`` pointing outside the allowed
    root is denied, and so is any absolute destination outside the repository.
    """
    directory = git_effective_directory(segment)
    if directory is not None and relative_path(directory) is None:
        return "Git -C directory outside the repository cannot receive command output."
    base = ROOT / directory if directory else ROOT
    for index, (token, _) in enumerate(segment):
        name, separator, attached = token.partition("=")
        if name.lower() not in GIT_WRITE_OPTION_NAMES:
            continue
        target = attached if separator else (segment[index + 1][0] if index + 1 < len(segment) else None)
        if not target:
            continue
        candidate = Path(target).expanduser()
        if not candidate.is_absolute():
            candidate = base / candidate
        try:
            lexical = Path(os.path.abspath(candidate))
            lexical.relative_to(ROOT)
        except ValueError:
            return "Command output outside the repository or through a symlink is forbidden."
        current = ROOT
        for part in lexical.relative_to(ROOT).parts:
            current = current / part
            if current.is_symlink():
                return "Command output outside the repository or through a symlink is forbidden."
    return None


def outside_write_denial(command: str) -> str | None:
    tokens = tokenize_shell(command)
    if tokens is None:
        return "Malformed shell quoting is denied fail closed."
    lowered = command.lower()
    segments = split_simple_commands(tokens)
    git_write_segments = git_write_option_segments(tokens)
    write_operation = bool(
        re.search(r"(?:^|[;&|]+\s*|>)(?:cp|mv|install|mkdir|touch|tee|ln|chmod|chown|truncate|dd|git|npm|python3?|node)\b", lowered)
    ) and not all(classify_git_segment(segment) == "read_only" for segment in segments)
    for operator, target in redirection_targets(tokens):
        if target not in {"/dev/null", "/dev/stdout", "/dev/stderr"} and relative_path(target) is None:
            return "Shell writes outside the repository are forbidden."
    if write_operation:
        for segment in segments:
            positions = writer_path_positions(segment)
            for index, (token, _) in enumerate(segment):
                if index not in positions:
                    continue
                clean = token.strip("'\"")
                if clean.startswith(("/", "~/", "../")) and relative_path(clean) is None:
                    return "Commands mutating paths outside the repository are forbidden."
    for segment in git_write_segments:
        denial = git_output_segment_denial(segment)
        if denial:
            return denial
    for segment in segments:
        denial = output_option_denial(segment)
        if denial:
            return denial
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
