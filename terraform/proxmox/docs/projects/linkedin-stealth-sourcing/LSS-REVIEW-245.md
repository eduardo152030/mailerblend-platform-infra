# PR #245 review evidence and independent handoff

## review-02 — current candidate handoff

- **Base sincronizada:** `d9d5cf739b007c989cd090fc159ad36002756830`.
- **Inicio de remediación:** `2e3a1f044816ee2a3912767fd743008c74d81d5f`.
- **Implementación/remediación:** sesión Cline actual del 03/12/2026. No es revisión independiente.
- **HEAD final y diff:** se registran en el cuerpo del PR; la sesión separada debe confirmarlos mediante API. Todo cambio posterior invalida los resultados siguientes.
- **Cambios:** endpoints QA Places/PageSpeed, defaults productivos fijos, credencial QA dedicada, allowlist local, anti-redirect, mezcla producción/QA fail-closed y autenticación previa.
- **Pruebas:** 11 tests +8 subtests PASS; Places/details/PageSpeed/web contra servidor HTTP loopback sintético; configuraciones ausentes/externas/inválidas y credenciales de producción en QA sin request; payload no controla URL; `py_compile`, bash -n y diff check PASS.
- **Namespace aislado:** sintaxis/carga, INPUT/FORWARD, reapply idempotente, SSH/monitoring y rollback PASS. Log `/tmp/lss-245-provider-nft-r3.log`.
- **Pendiente:** Docker DNAT/DOCKER-USER, Proxmox/LXC, IPv6 y CT637 runtime no ejecutados. No se llamaron providers reales ni se desplegó CT620.

La revisión independiente anterior no cubre este nuevo HEAD. Se requiere sesión independiente nueva, verificación del diff base→HEAD y aceptación PO separada para cualquier despliegue.

# Histórico — review-01

**Original HEAD:** `658a087eddf6fa77ffb58777bc331906bb8a72dc`.
**Base:** `06e45713a02c3f1d6829035c815de213809bf7dc`.

## Findings and remediations

| Severity | Finding | Remediation/evidence |
|---|---|---|
| High | INPUT-only candidate did not govern Docker-like forwarded traffic | FORWARD hook added with authorized CT619/new-connection and established/related behavior |
| High | Second load exited 0 but changed the ruleset | Atomic add/flush prelude; repeated rulesets compare byte-identical |
| Medium | Initial forward-denied harness result was route loss, not firewall proof | Routes restored after address changes; denied tests now exercise reachable server paths |
| Medium | PR had no automated check | `worker-security.yml` added to run the actual seven synthetic tests on Python 3.12 |
| High | Host `nft -c` failure was unclassified | Host lacks CAP_NET_ADMIN; disposable user/net namespace syntax/load succeeds. No host rules applied |

## Authentication/manual-only review

Constant-time comparison and fail-closed behavior run before body/provider work for all
three enrichment routes. Health is minimal; provider errors are generic. Compose default
startup excludes browser profile; explicit legacy profile remains unsupported and #231
stays open pending #218/#238/#235. CT619 is the identified consumer and requires coordinated
`X-Enrichment-Token` configuration before deployment; no direct CT618 consumer was found.

## Runtime evidence

`tests/crm/rehearse_lss_nft.sh` in new user/network/mount namespaces: syntax/load,
byte-stable reapplication, allowed/denied INPUT and FORWARD, established responses,
SSH/monitoring preservation, browser-port denial and rollback **PASS**. Log:
`/tmp/lss-nft-runtime-evidence.log`. Worker unit tests **7 passed**, Ruff E9/F and bash -n PASS.

Actual Docker DNAT/DOCKER-USER behavior, Proxmox/LXC interaction and IPv6 runtime were
not executed. Compose binds IPv4 only, but absence of an IPv6 runtime test is not a pass.
Docker is unavailable on this host; textual/namespace tests cannot prove Docker integration.

## Verdict

**BLOCKED — VALIDATION ENVIRONMENT REQUIRED.** Use a disposable Docker-capable VM/LXC
with appropriate CAP_NET_ADMIN to verify DNAT/DOCKER-USER, Proxmox firewall, LXC capabilities,
IPv4/IPv6, reapplication and rollback. Then reconcile after #244, rerun CI/combined tests,
and obtain independent review. No production or development-host firewall was applied.

## Rule 06 governance addendum

- Risk: HIGH (service authentication, firewall/network exposure, credential coordination).
- Route: AI technical review/remediation in the same session; **not** model A/B independent review.
- Final base synchronized to `8f4844dc2b5048d9e8bbf3dd8d73721a175b1ce5`; a new report on exact final SHA is mandatory.
- Rollback owner/trigger: CT620 owner halts on denied legitimate traffic, allowed unauthorized traffic or secret exposure; restore approved prior network/service config without reopening anonymous enrichment or browser outreach.
- Open integration blocks: Docker/Proxmox/IPv6 runtime environment, separate independent review, consumer token rollout plan and explicit owner acceptance of residual security risks.
