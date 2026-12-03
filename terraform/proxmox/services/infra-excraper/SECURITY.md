# CT620 Wave 1 repository security (not deployed)

- `signals-worker` requires `X-Enrichment-Token` on every non-health route. Missing or wrong configuration fails closed before request/provider processing.
- Inject `ENRICHMENT_API_TOKEN` through the protected deployment mechanism. `.env.example` contains names only; never commit the real value.
- `/health` is public and minimal; it no longer exposes provider credential presence.
- Compose binds legacy browser port 3000 to loopback and activates it only with the explicit `legacy-linkedin` profile. This is containment, not #238 retirement acceptance.
- Signals binds specifically to `192.168.1.120:3001`; candidate `security/enrichment.nft` allows CT619 and loopback only. The firewall file has not been installed or applied.
- `scripts/check-lss-manual-only.py <workflow.json>...` fails on browser login/search/invite/check/messaging and anti-detection patterns in versioned n8n definitions.

Deployment and rollback require separate authorization. Rollback must not restore public unauthenticated enrichment or autonomous LinkedIn outreach. #218/#238/#235 and #231 system-wide acceptance remain open.
