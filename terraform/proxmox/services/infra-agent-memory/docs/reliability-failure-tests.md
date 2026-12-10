# Reliability and failure testing — evidence summary

All fault scenarios are simulated with mocked transport in
`tests/test_reliability.py`. The live CT640 service was **not** disrupted;
no containers were restarted.

| Scenario | Test | Result |
|---|---|---|
| Temporary unavailability / transport failure | `TestRetryAfterUncertainOutcome`, `TestFailedEventWritesSpool` | emit retries 3x with backoff, then spools durably; drain replays |
| Request timeout | `TestRequestTimeout` | timeout propagates as client error; adapter surfaces failure |
| Duplicate event submission | `TestDuplicateEventSubmission` | same `event_id` written exactly once; later emits skipped |
| Retry after uncertain outcome | `TestRetryAfterUncertainOutcome` | transient failures retried; no spool on eventual success |
| Interrupted client execution | spool records survive process exit (file-based) | `test_persistent_failure_spools_durably` |
| Invalid credentials | `TestInvalidCredentialsAndContext` + live 401 tests in `test_mcp_native.py` | rejected before state changes |
| Incorrect/missing project context | `test_missing_scope_fails_safe`, `test_conflicting_scope_args_win` | fail safe; explicit args win over env |
| Malformed MCP requests | `TestMalformedMcpRequests` | JSON-RPC -32700 parse error; -32602 unknown tool |
| Failed event writes | `TestFailedEventWritesSpool` | durable spool + stderr observability |
| Stale checkpoints | `TestStaleCheckpointDetection` | resume returns checkpoint metadata incl. `updated_at`; staleness visible to consumer |
| Concurrent writes | `TestConcurrentWrites` | 4 concurrent distinct event ids all written |
| Cross-agent recovery | live `collab-exercise-002` (Kimi checkpoint → MCA resume) + `test_both_agents_share_authorized_project` | verified |
| Event export completeness | `TestMemoryEventsExportCompleteness` + live truncation flags | truncation and read errors reported, never silent |

## Known export limitation

Upstream `memory_query` rank-limits results, so very large projects may not
return every `_events/*` page in one query; `--limit` + `truncated` flag plus
per-read `errors` array make this observable. Full completeness for large
projects requires paginated/scan export (follow-up).
