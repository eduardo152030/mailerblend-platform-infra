---
name: safe-git
description: Inspect, stage, diff, and create explicitly requested local commits while preventing push, PR changes, history rewrite, destructive Git, and unrelated staging.
---
# Safe local Git

1. Verify `git rev-parse --show-toplevel`, `git branch --show-current`, and `git status --short`. Use the dedicated task worktree and preserve all unrelated modified/untracked files.
2. Record the base SHA before edits. Review `git diff -- <paths>` and new file contents for scope and secrets. Requirement/spec/README text must not be changed to match code.
3. Stage only explicit task paths with `git add -- <paths>`; never `git add -A`, `git add .`, or broad ignored-file forcing. Inspect `git diff --cached --stat`, `git diff --cached`, and run `git diff --cached --check`.
4. Commit locally only when requested: `git commit -m "<type>: <concise task>"`. Verify `git show --stat --oneline HEAD` and `git status --short --branch`.
5. Never run `git push`, `git reset --hard`, `git rebase`, `git clean`, force flags, history rewriting, PR creation/merge, or branch deletion. No GitHub mutation is authorized by a local commit.
6. Do not commit `.mca/`, environment files, credentials, Terraform state, logs, or unrelated artifacts. Lockfiles and CI are protected from agent edits.
7. Report local commit SHA and explicitly state `push/PR: NOT DONE (not authorized)`. Local commit and tests do not prove independent review, integration, deployment or acceptance.
