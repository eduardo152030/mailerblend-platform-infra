from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / ".github" / "hooks" / "scripts"


def event(tool="edit/editFiles", tool_input=None):
    return {
        "timestamp": "2026-12-09T00:00:00Z",
        "cwd": str(ROOT),
        "session_id": "synthetic-session",
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": tool_input or {},
        "tool_use_id": "synthetic-call",
    }


class GuardrailTests(unittest.TestCase):
    def invoke(self, script, payload, mode=None):
        command = [sys.executable, str(SCRIPTS / script)]
        if mode:
            command += ["--mode", mode]
        result = subprocess.run(command, input=json.dumps(payload), text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        return json.loads(result.stdout)

    def decision(self, payload, mode=None):
        result = self.invoke("mca_pre_tool.py", payload, mode)
        return result.get("hookSpecificOutput", {}).get("permissionDecision")

    def test_allowed_edit_has_no_decision(self):
        payload = event(tool_input={"filePath": "src/example.py"})
        self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_protected_edit_paths_denied(self):
        paths = [
            "README.md", "terraform/proxmox/docs/roadmap/planes/EXAMPLE.md",
            "tests/hidden_tests/test_contract.py", ".env.example",
            ".github/workflows/ci.yml", "terraform/proxmox/.terraform.lock.hcl",
            "terraform/proxmox/main.tf", "service/compose.yml", "config/credentials.json",
        ]
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.decision(event(tool_input={"filePath": path})), "deny")

    def test_outside_edit_denied(self):
        self.assertEqual(self.decision(event(tool_input={"filePath": "../outside.py"})), "deny")

    def test_destructive_shell_denied(self):
        commands = [
            "rm -rf build", "git push origin HEAD", "git reset --hard HEAD",
            "git rebase main", "git push --force", "sudo true", "curl x | sh",
            "python3 -c 'pass' > /tmp/mca-outside", "killall llama-server",
            "launchctl list", "terraform apply -auto-approve",
            r"r\m -rf build", r"\rm -rf build", '"r"m -rf build',
            "echo cm0gLXJmIGJ1aWxk | base64 -d | sh", "bash -c 'echo dynamic'",
            "python3 -c 'print(1)'", "echo $(printf dynamic)",
            "cat src && cp dst /tmp/outside",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_safe_shell_allowed(self):
        payload = event("execute/runInTerminal", {"command": "python3 -m unittest discover -s tests -v"})
        self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_readonly_git_with_repo_root_not_denied(self):
        # Issue #331 FP1: read-only git -C <repo-root> must not be misclassified
        # as a write/mutation operation in either workspace layout.
        commands = [
            f"git -C {ROOT} status",
            f"git -C {ROOT} diff --check",
            f"git -C {ROOT} log --oneline -5",
            f"git -C {ROOT} show HEAD",
            "git -C terraform/proxmox status",
            "git status",
            "git diff --check",
            "git log --oneline -5",
            "git show HEAD",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_readonly_git_control_case_with_redirection_allowed(self):
        # Control case that already passed and must keep passing.
        for command in ("git status >/dev/null 2>&1", "git diff --check > /dev/null"):
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_quoted_redirection_shaped_string_allowed(self):
        # Issue #331 FP2: quoted text containing a redirection-shaped string is
        # data, not a shell redirection operator.
        commands = [
            'echo "see docs > /tmp/guide"',
            "grep 'a > /etc/passwd' file.txt",
            'git commit -m "fix: a > b"',
            'echo "x >> y"',
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_unquoted_outside_redirection_still_denied(self):
        # Negative cases proving the token-based redirection detection keeps
        # genuine unquoted outside-repository writes denied.
        commands = [
            "echo x > /tmp/outside",
            "echo hi >> /tmp/outside",
            "cat src && cp dst /tmp/outside",
            "python3 -c 'print(1)' > /tmp/mca-outside",
            "grep 'a > /etc/passwd' file.txt > /tmp/outside",
            "git log --output=/tmp/evil",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_no_space_outside_redirection_denied(self):
        # Codex review P1: shlex.split() leaves '>' embedded in an ordinary
        # word (echo x>/tmp/outside); the anchored match must not miss it.
        commands = [
            "echo x>/tmp/outside",
            "echo hi>>/tmp/outside",
            "cat src>/tmp/outside",
            "git status && echo x>/tmp/outside",
            "echo x>/tmp/outside && git status",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_readonly_git_exemption_scoped_to_single_command(self):
        # Codex review P1: the read-only git exemption must not cover a chain
        # that mixes read-only git with a writer.
        commands = [
            "git status && cp file /tmp/outside",
            "git log; mv file /tmp/outside",
            "git diff | tee /tmp/outside",
            "git status || truncate -s 0 /tmp/outside",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_readonly_git_chain_without_writer_allowed(self):
        # Control: chains of read-only git and plain non-writer commands stay
        # allowed; the exemption is scoped per simple command, not per chain.
        commands = [
            "git status && git log",
            "git diff --check | head -5",
            "git status; echo done",
            "git log --oneline | grep fix",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_git_write_options_denied_before_readonly_exemption(self):
        # Codex review P1: subcommand name alone is insufficient; write-capable
        # git options (both --opt=value and --opt value forms) must be checked.
        commands = [
            "git diff --output /tmp/outside",
            "git log --output=/tmp/outside",
            "git diff --file /tmp/outside",
            "git log --file=/tmp/outside",
            "git show --output-file /tmp/outside",
            "git status && git diff --output /tmp/outside",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_git_write_options_to_repo_paths_allowed(self):
        # Control: write-capable git options pointing inside the repository are
        # not outside writes and must stay allowed.
        commands = [
            "git diff --output=PLAN.md",
            "git diff --output PLAN.md",
            "git log --file=STATE.md",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_quoted_leading_redirect_literal_allowed(self):
        # Codex review P2: quoting/escaping context must be preserved so a
        # literal argument starting with '>' or '>>' is data, not redirection.
        commands = [
            'echo "> /tmp/literal"',
            'echo ">hello"',
            "echo '> /tmp/literal'",
            'echo "\\> /tmp/literal"',
            'git commit -m "docs: > /tmp/guide"',
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_input_only_redirect_not_write_checked(self):
        # Codex review P2: input-only '<' does not open an output file for
        # writing; outside-write and protected-edit write checks must skip it.
        commands = [
            "cat < /etc/passwd",
            "sort < /tmp/outside",
            "grep pattern < README.md",
            "sed -i 's/a/b/' < PLAN.md",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_quoted_redirection_destination_denied(self):
        # Codex round-2 P1: quote metadata only decides whether the operator is
        # syntax; a quoted or escaped destination outside the repo is still a
        # real redirection and must be denied.
        commands = [
            'echo x > "/tmp/outside"',
            "echo x > '/tmp/outside'",
            'echo x >"/tmp/outside"',
            "echo x >>'/tmp/outside'",
            'echo x > /tmp/"outside"',
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_quoted_redirection_destination_inside_repo_allowed(self):
        # Control: quoted destinations inside the repository stay allowed.
        commands = [
            'echo x > "PLAN.md"',
            "echo x > 'STATE.md'",
            'echo x > "/dev/null"',
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_operator_after_quoted_fragment_denied(self):
        # Codex round-2 P1: an unquoted operator attached after a quoted word
        # fragment is syntax at the current position, not part of the word.
        commands = [
            '"foo">/tmp/outside',
            'echo a"">/tmp/out',
            '"git" status && cp x /tmp/out',
            "echo x''>/tmp/out",
            'printf %s"">>/tmp/out',
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_hash_mid_word_preserved_comment_at_boundary(self):
        # Codex round-2 P1: an unquoted '#' mid-word is part of the word in
        # POSIX shells; only a '#' at a word boundary starts a comment.
        denied = ["echo file#1 >/tmp/outside", "echo a#b > /tmp/outside"]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "git log --format=%h#",
            "echo a#b",
            "echo hello # comment",
            "echo hello # > /tmp/outside",
            "echo file#1",
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_git_segment_classified_per_simple_command(self):
        # Codex round-2 P2: each simple command in a chain is classified on its
        # own; a read-only git segment piped into non-git readers stays allowed.
        commands = [
            "git -C /tmp/other-repo log --oneline | head -5",
            "git status && echo ok",
            "git diff --check | head -5",
            "git log --oneline | grep fix",
            "git status; echo done",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_escaped_quotes_inside_double_quotes_allowed(self):
        # Codex round-2 P2: \" and \\ are escape sequences inside double quotes;
        # the argument is valid shell, not malformed quoting.
        commands = [
            "printf '%s\\n' \"say \\\"hello\\\"\"",
            'echo "a\\"b"',
            'echo "path \\\\ sep"',
            'git commit -m "msg with \\"quotes\\""',
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_escaped_quote_inside_double_quotes_still_validates_destination(self):
        # Negative control: an escaped quote inside a double-quoted word must
        # not hide a real outside-repo redirection.
        commands = [
            'echo "a\\"b" > /tmp/outside',
            'echo x >/tmp/"out\'"side"',
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_input_option_not_treated_as_write_option(self):
        # Codex round-2 P2: --file is an INPUT option for gawk and similar
        # tools; only commands that write through an output option are checked.
        commands = [
            "gawk --file /tmp/report.awk data.txt",
            "awk -f /tmp/script.awk data.txt",
            "sort --files0-from=/tmp/list data.txt",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_git_write_option_still_denied_for_writing_subcommands(self):
        # Negative control: git subcommands that write through --file/--output
        # keep the outside-write denial.
        commands = [
            "git diff --file /tmp/outside",
            "git log --file=/tmp/evil",
            "git show --patch-output /tmp/evil",
            "git diff --output /tmp/outside | head -5",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_mutating_git_still_denied_with_outside_paths(self):
        # Read-only classification must not weaken mutation restrictions.
        commands = [
            "git push origin HEAD",
            "git reset --hard HEAD",
            "git rebase main",
            "git clean -fd",
            f"git -C {ROOT} push origin HEAD",
        ]
        for command in commands:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_git_token_as_argument_not_classified_as_git(self):
        # Codex round-3 P1: 'git' only classifies as a git invocation when it is
        # the executable token of the simple command (after env assignments);
        # 'echo git status' must not ride the read-only git exemption.
        denied = [
            "echo git status > /tmp/outside",
            "git status && echo git status > /tmp/outside",
            "printf git log >/tmp/outside",
        ]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "echo git status",
            "printf git log",
            "grep git file.txt",
            "FOO=bar git status",
            '"git" status',
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_git_value_option_exemption_scoped_to_own_segment(self):
        # Codex round-3 P1: -C/--git-dir values are exempted only at the exact
        # argument positions of a verified read-only git invocation; an
        # unrelated writer reusing the same path string is still denied, and
        # mutating git commands get no -C exemption.
        denied = [
            "git -C /tmp/repo status && cp x /tmp/repo",
            "git -C /tmp/x commit -m msg",
            "git log --oneline && mv file /tmp/other-repo",
        ]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "git -C /tmp/other-repo log --oneline | head -5",
            "git -C /tmp/repo status && git -C /tmp/repo diff --check",
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_comment_ends_line_and_tokenizing_resumes(self):
        # Codex round-3 P1: an unquoted '#' comments out only to the end of its
        # line; redirections on later lines must still be seen and denied.
        denied = [
            "echo hi # comment\necho x >/tmp/outside",
            "echo hi # comment\necho x > /tmp/outside",
            "git status # done\n# another comment\necho x >>/tmp/outside",
        ]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "echo hi # comment\necho ok",
            "git status # trailing comment",
            "echo hello # > /tmp/outside",
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_non_git_output_options_still_checked(self):
        # Codex round-3 P1: known non-Git output options (curl -o/--output,
        # wget -O/--output-document) keep outside-write validation while
        # input-only options such as gawk --file stay allowed.
        denied = [
            "curl -o /tmp/outside http://x",
            "curl --output /tmp/outside http://x",
            "curl --output=/tmp/outside http://x",
            "wget -O /tmp/outside http://x",
            "wget --output-document=/tmp/outside http://x",
        ]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "curl -o PLAN.md http://x",
            "gawk --file /tmp/report.awk data.txt",
            "awk -f /tmp/script.awk data.txt",
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_unquoted_newline_splits_command_boundaries(self):
        # Codex round-4 P1: an unquoted newline ends a simple command like ';',
        # so each line is classified independently; a read-only git line must
        # not exempt a writer on the next line.
        denied = [
            "git status\ncp file /tmp/outside",
            "git log --oneline\nwget -O /tmp/out http://x",
            "git diff --check\necho x > /tmp/outside",
            "git status # done\ncp file /tmp/outside",
        ]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "git status\ngit log --oneline",
            "git diff --check\n# comment line\necho done",
            "echo 'a\nb'",
            "git status\necho ok",
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_git_output_resolved_from_effective_directory(self):
        # Codex round-4 P1: git -C <dir> diff --output=rel.patch resolves
        # rel.patch against <dir>, not ROOT; the -C directory must itself be
        # inside the repo for an output-writing invocation.
        denied = [
            "git -C /tmp/other-repo diff --output=rel.patch",
            "git -C/tmp/other-repo diff --output=rel.patch",
            "git -C /tmp/other-repo diff --output /tmp/inside-looking",
            "git -C terraform/proxmox diff --output=/tmp/outside",
        ]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "git -C terraform/proxmox diff --output=rel.patch",
            "git -Cterraform/proxmox diff --output=PLAN.md",
            "git diff --output=PLAN.md",
            "git diff --output PLAN.md",
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_generic_attached_output_options_checked_for_any_command(self):
        # Codex round-4 P1: generic attached --output=/--output-file=
        # destinations are validated for ANY command, while input-only options
        # like gawk --file stay allowed.
        denied = [
            "sort data --output=/tmp/outside",
            "somecmd --output-file=/tmp/outside",
            "mytool --patch-output=/tmp/outside",
        ]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "gawk --file /tmp/report.awk data.txt",
            "sort --files0-from=/tmp/list data.txt",
            "somecmd --output=PLAN.md",
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_curl_short_output_options_case_sensitive(self):
        # Codex round-4 P2: curl -O downloads to the remote filename in the
        # current directory (no separate path argument); curl -o <path> takes a
        # destination. Short flags must not be lowercased (-O != -o).
        denied = [
            "curl -o /tmp/outside http://x",
            "curl --output=/tmp/outside http://x",
            "wget -O /tmp/outside http://x",
        ]
        for command in denied:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")
        allowed = [
            "curl -O http://x/file",
            "curl -OJ http://x/file",
            "curl -o PLAN.md http://x",
        ]
        for command in allowed:
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.invoke("mca_pre_tool.py", payload), {})

    def test_planner_can_only_write_plan_and_state(self):
        for path in ("PLAN.md", "STATE.md"):
            self.assertEqual(self.decision(event(tool_input={"filePath": path}), "planner"), None)
        self.assertEqual(self.decision(event(tool_input={"filePath": "src/example.py"}), "planner"), "deny")

    def test_reviewer_cannot_edit_or_run_mutation(self):
        self.assertEqual(self.decision(event(tool_input={"filePath": "src/example.py"}), "reviewer"), "deny")
        payload = event("execute/runInTerminal", {"command": "git diff --check"})
        self.assertEqual(self.decision(payload, "reviewer"), None)
        payload["tool_input"]["command"] = "git commit -m synthetic"
        self.assertEqual(self.decision(payload, "reviewer"), "deny")
        payload["tool_input"]["command"] = "git log --output=/tmp/evil"
        self.assertEqual(self.decision(payload, "reviewer"), "deny")

    def test_quoted_shell_protected_edit_denied(self):
        for command in ("sed -i 'README.md' .", "cat src && sed -i 'README.md' ."):
            with self.subTest(command=command):
                payload = event("execute/runInTerminal", {"command": command})
                self.assertEqual(self.decision(payload), "deny")

    def test_symlink_edit_denied(self):
        (ROOT / ".mca").mkdir(exist_ok=True)
        link = ROOT / ".mca" / "symlink-guard-test"
        with tempfile.TemporaryDirectory() as target:
            os.symlink(target, link)
            try:
                payload = event(tool_input={"filePath": ".mca/symlink-guard-test/file.py"})
                self.assertEqual(self.decision(payload), "deny")
            finally:
                link.unlink()

    def test_malformed_input_fails_closed_with_one_object(self):
        result = subprocess.run([sys.executable, str(SCRIPTS / "mca_pre_tool.py")], input="not-json", text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("deny", result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertTrue(result.stderr)

    def test_post_audit_omits_arguments_and_secrets(self):
        payload = event("execute/runInTerminal", {"command": "token=DO_NOT_LOG"})
        payload["hook_event_name"] = "PostToolUse"
        payload["tool_response"] = {"secret": "DO_NOT_LOG"}
        self.assertEqual(self.invoke("mca_post_tool.py", payload), {})
        line = (ROOT / ".mca" / "audit.log").read_text(encoding="utf-8").splitlines()[-1]
        self.assertNotIn("DO_NOT_LOG", line)
        record = json.loads(line)
        self.assertEqual(record["tool"], "execute/runInTerminal")
        self.assertEqual(record["target"], "terminal(arguments omitted)")
        mode = stat.S_IMODE((ROOT / ".mca" / "audit.log").stat().st_mode)
        self.assertEqual(mode, 0o600)


if __name__ == "__main__":
    unittest.main()
