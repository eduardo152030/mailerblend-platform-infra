# LSS — handoffs para sesiones de revisión independiente

Regla 06 / dirección PO: la sesión Cline del 03/12/2026 implementó/remedió y ejecutó pruebas, pero **no puede declarar revisión independiente**. No se crea evidencia A/B ficticia. Cada PR requiere una sesión separada y el propietario decide aprobación/merge.

| PR | Alcance | Identidad de partida | Evidencia/handoff |
|---|---|---|---|
| #244 | CRM integrity | HEAD inicialmente verificado `c69b5af1941aa1a3b58c7b548e3c0e06690e6b91`; base histórica `8f4844dc…` | `LSS-WAVE1-INTEGRATION-REVIEW.md`, `LSS-REVIEW-244.md`; repetir contra HEAD/base publicados actuales |
| #245 | Worker security/provider QA | Remediación parte de `2e3a1f044816ee2a3912767fd743008c74d81d5f`; base `d9d5cf739b007c989cd090fc159ad36002756830` | `LSS-REVIEW-245.md`; 11 tests+8 subtests y nft namespace; Docker/Proxmox/IPv6 pendientes |
| #252 | CT637 QA preservation | Ronda inicial `09e6cef170ed09e76d2e9a20b26b635f57a00f6b`; nueva ronda parte de ese SHA | Este handoff, plan `LSS-WAVE2-CT637-QA.md`, manifiesto/plan evidence y tests |
| #253 | Consent v2 #246 | Base `d9d5cf739b007c989cd090fc159ad36002756830` | `LSS-REVIEW-246-HANDOFF.md`; matriz main/#244/#246/temporal y 16 PG cases |
| PR #192 dependiente | Artifact definitions | Inicio `09e6cef170ed09e76d2e9a20b26b635f57a00f6b`; actualizar si #252 avanza | `LSS-REVIEW-192-HANDOFF.md`; 17 tests local, build real BLOCKED |

## Procedimiento obligatorio del revisor

1. Abrir issue/plan y PR; consultar API `headRefOid`, `baseRefOid/baseRefName`, mergeability, reviews y checks.
2. Comparar esos valores con el cuerpo del PR, que registra HEAD final exacto, base, sesión de implementación y artefacto diferencial. Si difieren, detener: evidencia stale.
3. Revisar diff base→HEAD completo y el diff de la ronda; verificar archivos/alcance, secretos y dependencias nativas. No aprobar por una revisión de un SHA anterior.
4. Contrastar logs o repetir pruebas en entorno aislado. Distinguir passed/failed/skipped/not executed/blocked; no aceptar ausencia de checks como CI.
5. Registrar criterios y pendientes en el documento de revisión de esa sesión. El propietario emite aprobación desde GitHub; Cline no mergea.
6. Cualquier commit, rebase o cambio de base posterior inicia otra ronda y exige nueva revisión del candidato resultante.

## Límites que ninguna revisión documental puede marcar PASS

Docker image builds/SBOM reales, Docker DNAT/DOCKER-USER, Proxmox/LXC/IPv6, CT637 runtime, backup/off-host/timed restore, estable QA funcional vivo, despliegue, producción y aceptación PO requieren evidencia propia y autorizaciones separadas.
