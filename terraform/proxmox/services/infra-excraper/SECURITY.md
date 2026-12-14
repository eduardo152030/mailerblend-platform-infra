# CT620 Wave 1 repository security (not deployed)

- `signals-worker` requires `X-Enrichment-Token` on every non-health route. Missing or wrong configuration fails closed before request/provider processing.
- Inject `ENRICHMENT_API_TOKEN` through the protected deployment mechanism. `.env.example` contains names only; never commit the real value.
- `/health` is public and minimal; it no longer exposes provider credential presence.
- Compose binds legacy browser port 3000 to loopback and activates it only with the explicit `legacy-linkedin` profile. This is containment, not #238 retirement acceptance.
- Signals binds specifically to `192.168.1.120:3001`; candidate `security/enrichment.nft` allows CT619 and loopback only. The firewall file has not been installed or applied.
- `scripts/check-lss-manual-only.py <workflow.json>...` fails on browser login/search/invite/check/messaging and anti-detection patterns in versioned n8n definitions (attended Chromium/Playwright outreach stays in the CRM workspace under ADR-003).

Deployment and rollback require separate authorization. Historical CT619 Lead Enrichment is the identified consumer; its credential/header configuration must be coordinated before enabling token enforcement. No direct CT618 enrichment consumer was found. n8n remains inactive. Rollback must not restore public unauthenticated enrichment or autonomous LinkedIn outreach. #218/#238/#235 and #231 system-wide acceptance remain open.

## Provider endpoint trust

`LSS_PROVIDER_MODE` defaults to `production` and uses only fixed Google Places/PageSpeed URLs. QA requires `qa`, both `LSS_QA_*` URLs and a dedicated synthetic `LSS_QA_PROVIDER_KEY`. Only `http` on `mock-providers`, localhost or loopback is accepted; credentials in URLs, external hosts, redirects and production Google keys in QA are rejected. Requests cannot override endpoints. Authentication runs before provider configuration or processing.

## Independent review runtime evidence

A guarded disposable user/network/mount namespace rehearsal (`tests/crm/rehearse_lss_nft.sh`) passed actual nft syntax/load, byte-stable reapplication, allowed and denied INPUT/FORWARD traffic, established responses, SSH/monitoring preservation, browser-port denial and rollback. INPUT alone is insufficient for published containers; the candidate now includes FORWARD. Evidence: `/tmp/lss-nft-runtime-evidence.log`.

Actual Docker DNAT/DOCKER-USER interaction and IPv6 runtime were not tested because this host has no Docker. Compose publishes IPv4 only. The firewall gate remains BLOCKED pending a Docker-capable isolated VM/LXC test with Proxmox firewall/LXC capabilities and Docker forwarding/NAT observed; never use CT620 for that rehearsal.
