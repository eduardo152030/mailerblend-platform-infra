# Authorized enrichment contract v1

`openapi.json` is the supported machine-readable contract for health and Places/PageSpeed/local-web enrichment. All POSTs require `X-Enrichment-Token`, a JSON object and the declared field/body/batch limits. Unknown fields are rejected; `provider_url` is never accepted or forwarded. QA providers resolve only to the separately configured local mock hosts.

Historical `/login`, `/search/people`, `/job/invite` and `/job/check-connection` browser-worker routes are not supported target APIs and intentionally absent here. No contract authorizes LinkedIn login, search, invitations, messages, retries, anti-detection or account-restriction bypass. Outreach remains human-only.

Compatibility: reject malformed/unknown/oversized input before provider I/O; normalize surrounding whitespace, default pack to GUARDIAN and uppercase approved packs; keep existing success/error status codes. Changes require a contract version and isolated mocked compatibility tests. No production deployment or external provider use is implied.
