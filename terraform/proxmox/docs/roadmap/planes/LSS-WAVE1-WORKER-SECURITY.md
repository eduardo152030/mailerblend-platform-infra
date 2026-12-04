# LSS Wave 1 — CT620 security and manual-only policy (#230/#231)

- **Estado:** IN PROGRESS; cambios controlados por repositorio, sin despliegue.
- **Rama/worktree:** `feat/lss-wave1-worker-security`, `/home/jainer/work/mailerblend-platform-infra-lss-wave1-security`.
- **Base y SHA inicial `implementation`:** `06e45713a02c3f1d6829035c815de213809bf7dc`.
- **Wave 0:** PR #237 MERGED en `06e45713a02c3f1d6829035c815de213809bf7dc`.
- **Epics:** #181; root #173. Coordinación posterior: #218/#238/#235.

## Alcance

Añadir autenticación fail-closed a signals-worker, proteger logs/errores, definir
credencial de servicio y health mínimo. Restringir binds y dejar linkedin-worker
fuera del conjunto Compose por defecto; no ejecutar firewall ni cambiar CT620.
Añadir política/test estático que impida rutas o workflows target de login,
search/invite/check, mensajería browser, evasión o retries de outreach.

No se mejora anti-detection, no se ejecutan providers/LinkedIn, no se retira
permanentemente el worker (#238), no se reemplaza n8n (#218) y no se afirma
cumplimiento system-wide hasta completar dependencias y pruebas #235.

## Criterios y pruebas

- Health no exige secreto ni expone credenciales/rutas de sesión.
- Todo enrich sin token/vencido/incorrecto falla antes de llamar providers.
- Token por header, comparación constant-time y errores sin valores sensibles.
- Compose publica solo lo necesario y linkedin-worker requiere perfil legacy explícito.
- Config de red/firewall versionada y validada estáticamente, sin aplicarla.
- Enrichment legítimo con token usa mocks y conserva contrato.
- Policy checker rechaza endpoints/prohibited flags y workflows con efectos LinkedIn.
- Tests unitarios/Flask aislados, compose/YAML estático, auth negativos y secret scan.

## PR y aceptación

Un PR para #230+#231 y #181, sin cierre automático. #231 queda abierto hasta
  #218/#238/#235 y validación completa. No producción ni provisión QA. Rollback:
restaurar Compose previo solo preservando el bloqueo de outreach; rotar credencial
mediante mecanismo protegido, nunca Git.

## Resultado

Implementación local lista para revisión. Python 3.12: 7/7 tests PASS para auth
negativa en los tres endpoints, token válido/mock, health mínimo, errores sin
secreto, Compose/firewall estático y policy checker; Ruff E9/F PASS y Markdown
PASS. `nft -c` local devolvió 1 sin diagnóstico usable: validación estática solamente;
no se aplicó firewall ni se afirma sintaxis validada por nft.

No hubo providers reales, producción, firewall live, QA persistente ni LinkedIn.
  #230 requiere revisión y despliegue/verificación separados. #231 queda abierto:
la aceptación system-wide depende de #218/#238/#235.
**PR:** [#245](https://github.com/eduardo152030/mailerblend-platform-infra/pull/245).

## Ronda `review-02` — endpoint injection QA

- **Inicio de remediación:** `2e3a1f044816ee2a3912767fd743008c74d81d5f`, tras sincronizar `origin/main` `d9d5cf739b007c989cd090fc159ad36002756830`.
- **Sesión:** implementación/remediación Cline actual; la evidencia anterior queda histórica y no es revisión independiente del nuevo candidato.
- **Alcance añadido:** endpoints Google Places/PageSpeed configurables solo en QA, credencial QA separada, defaults productivos explícitos, fail-closed tras autenticación y pruebas sintéticas sin red externa.
- **Resultado local:** 11 tests +8 subtests PASS, incluidos mocks reales loopback y mezcla de credenciales/egress inválido sin request. Namespace nft aislado PASS en sintaxis, carga, forwarding, reapply y rollback (`/tmp/lss-245-provider-nft-r3.log`). Docker NAT/DOCKER-USER, Proxmox/LXC e IPv6 siguen NOT TESTED.

## Ronda `review-01` — revisión independiente histórica

- **SHA original revisado:** `658a087eddf6fa77ffb58777bc331906bb8a72dc`.
- **Alcance:** auth/consumidores, contención manual-only, nftables real aislado,
  forward/Docker path, idempotencia/rollback e integración temporal con PR #244.
- **Evidencia inicial:** host sin CAP_NET_ADMIN (`nft -c` 1 sin salida); namespace
  user+net desechable acepta sintaxis/carga (`CHECK_EXIT=0`, `LOAD_EXIT=0`).
  La cadena INPUT no prueba forwarding Docker; hace falta forward y tráfico real.
- **Límite:** no firewall host/producción, no Docker instalado, no merge ni despliegue.
- **Resultado:** remediación `2705f318`; FORWARD+idempotencia, workflow CI y rehearsal
  real aislado PASS. Integración local `82bb1dd4`: 7 security +13 CRM PASS, nft PASS.
  Docker NAT/Proxmox/IPv6 runtime sigue NOT TESTED. Veredicto BLOCKED — VALIDATION
  ENVIRONMENT REQUIRED; regla 06 exige sesión independiente nueva y aceptación PO high-risk.
