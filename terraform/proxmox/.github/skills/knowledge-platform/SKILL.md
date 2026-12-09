---
name: knowledge-platform
description: Search, reconcile, publish, diagram, and verify canonical CT633 Outline documentation for project onboarding, architecture, decisions, runbooks, or Sistenovo documentation under rule 16.
---
# Centralized knowledge platform

Work autonomously inside the authorized documentation scope. For `repository-only` or `local documentation only`, omit all CT633 writes.

## Connection and discovery

Use CT633 `OUTLINE_URL=https://infra-doc.mailerblend.com`, CT634 `https://infra-diagrams.mailerblend.com`, and the approved strict CT635 tunnel, normally `PLANTUML_URL=http://127.0.0.1:18080`. `OUTLINE_API_TOKEN` and `OUTLINE_BROWSER_STATE` must already come from the approved private environment. Never print/export them into files, inspect source for keys, request cookies, or disable TLS/SSH verification. If missing, report the exact variable once.

From repository root, search before every create and read canonical UUID/revision:

```bash
python3 terraform/proxmox/docs/runbooks/knowledge-platform/outline-example.py collections
python3 terraform/proxmox/docs/runbooks/knowledge-platform/outline-example.py search 'Sistenovo'
python3 terraform/proxmox/docs/runbooks/knowledge-platform/outline-example.py read "$DOC_ID"
```

Retrieve architecture, approved decisions, implementations, current status and pending tasks. Search titles and synonyms, select the canonical project collection/UUID, and resolve ambiguity before writing. Contrast with local Git evidence and read-only `gh repo view`/`gh api`; never push, create PRs, or treat a proposal as approved.

## Create or patch

Prepare concise professional Markdown in `.mca/content/`: title, owner, audience, classification, state, sources/date, executive summary, scope, evidence, decisions, risks, next steps and history. Separate facts, observed runtime, assumptions, proposals, approved decisions and `PENDIENTE`. Use project naming/taxonomy; do not duplicate decision records.

Create only after negative duplicate search:

```bash
python3 terraform/proxmox/docs/runbooks/knowledge-platform/outline-example.py create "$COLLECTION_ID" 'Sistenovo · Topic' .mca/content/draft.md
```

For an existing page, save a unique old passage and its verified replacement, then use the last observed revision:

```bash
python3 terraform/proxmox/docs/runbooks/knowledge-platform/outline-example.py patch "$DOC_ID" "$DOC_REVISION" .mca/content/old.md .mca/content/new.md
```

Use minimal `lastRevision` patches. Preserve human/unmanaged text. On 409, timeout or uncertain write, reread/search and reconcile; never replace the whole page or retry blindly. Creating/moving collections, permissions, deletion and mass migration need separate explicit authorization.

## Draw.io and PlantUML

Draw.io requires the approved private browser state and the definitive document block. Use the versioned browser driver with `inspect` or authorized `drawio`, never an unauthenticated session:

```bash
python3 terraform/proxmox/scripts/knowledge-platform/e2e-browser-docs.py --state "$OUTLINE_BROWSER_STATE" --document-record .mca/content/document.json inspect
python3 terraform/proxmox/scripts/knowledge-platform/e2e-browser-docs.py --state "$OUTLINE_BROWSER_STATE" --document-record .mca/content/document.json drawio
```

Verify save, reload, reopen and second edit; retain editable XML, not only screenshots. `prepare` and `login` are only for separately authorized synthetic tests.

PlantUML uses one stable key and exactly one marker pair. Version `.puml` where approved, then publish PNG plus editable source:

```bash
python3 terraform/proxmox/scripts/knowledge-platform/publish.py \
  --outline "$OUTLINE_URL" --renderer "$PLANTUML_URL" \
  --document "$DOC_ID" --diagram-key STABLE_KEY diagram.puml
```

Read back document, PNG and source; compare hashes and outside-block text. Repeat to require `unchanged` with no new revision/attachments. No remote includes.

## Acceptance

Verify URL, UUID, collection, hierarchy, revision, links, images and visual result without adding probe nodes. Report before/after revisions, read-back/idempotency evidence, blockers and pending approvals. Use synthetic data for tests. Never expose secrets, change infrastructure, rewrite specs/README requirements to match code, access production ai-memory, or touch llama-server.
