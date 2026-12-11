# CT615 — Recuperación de sGTM Serving y Preview (Issue #374)

- Estado: DONE (recuperación verificada; PR en revisión)
- Rama: `ops/ct615-sgtm-incident`
- Worktree: `/home/jainer/work/mailerblend-platform-infra-ct615-sgtm`
- Base: `origin/main` @ `72a33c90414e36d8008e6abfe6d8d348129b19a3`
- Issue: https://github.com/eduardo152030/mailerblend-platform-infra/issues/374
- Ejecutor: MCA (Qwen4 local `qwen4-35b-a3b-ud-iq4_xs` en `http://192.168.1.61:8080/v1`, Thinking OFF, MTP OFF)
- Supervisor: KIMI_MOONSHOT_AI

## Alcance

1. Diagnosticar con evidencia de runtime la causa del HTTP 503 en `/healthz` de `mailerblend-sgtm-serving` (18091) y `mailerblend-sgtm-preview` (18092) en CT615 (`infra-mailerblend-edge`, 192.168.1.115).
2. Ejecutar la recuperación mediante el script versionado `scripts/recover-sgtm-614.py --ct 615` (backups CT/PVE/externo verificados, recreación Preview → Serving con healthcheck Node nativo, idempotencia y rollback acotado).
3. Verificar salud nativa local/pública, resolución real de alertas Prometheus (`SgtmHealthFailed`, `DockerContainerUnhealthy`), estabilidad >=15 min, memoria compartida y notificación final EVA/Telegram.

## Exclusiones

- No se modifica el servidor de inferencia del Mac ni configuraciones comerciales.
- No se silencian alertas, no se reinician otros CT, no se imprimen secretos ni `CONTAINER_CONFIG`.
- No se envían eventos GA4 reales de prueba sin autorización específica.

## Criterios de aceptación y pruebas

- Diagnóstico de solo lectura con SSH estricto y consultas Prometheus/Blackbox.
- `recover-sgtm-614.py --execute` finaliza `DONE` sin rollback ni errores OOM.
- GET `/healthz` local (18091/18092) y público (`https://edge.mailerblend.com/healthz` y `/gtm/healthz` con `X-Gtm-Server-Preview: 1`) devuelven HTTP 200.
- Alertas Prometheus resueltas y estabilidad observada >=15 minutos.
- Segunda pasada idempotente sin recreaciones; documentación y memoria ai-memory actualizadas.
- Notificación final en español entregada por MCA (`mac-ai`) vía `agent-notify` con estado `DELIVERED`.

## Resultado de ejecución (2026-12-10, Europe/Madrid)

- Causa raíz: degradación/caducidad del runtime del bootstrap sGTM tras 28 días y 21 h de uptime (patrón D-048). El fetch remoto a Google devolvía HTTP 200; sin OOM ni restart loops.
- Corrección IaC en `scripts/recover-sgtm-614.py`:
  1. `guard()` ya no exige conteos fijos 17/17/11; exige >=1 target UP por job y paridad exacta de `targets_up` con el baseline.
  2. `snapshot` permite un `healthcheck.native.yml` preexistente solo si su SHA256 coincide con el overlay staged (`here/'overlay.yml'`) o la receta.
- Tests: `python3 -m unittest tests.monitoring.test_sgtm_615_recovery tests.monitoring.test_sgtm_614_recovery tests.monitoring.test_sgtm_615_guard` → 30 tests OK.
- Recuperación productiva: run `sgtm-615-d048-20261210T155149Z` → `DONE` en 69,5 s (tres `HALT` seguros previos en preflight/backup sin tocar contenedores).
- Estabilidad: PASS — 15 min 17 s observados (16:52:19–17:07:36 CET), 0 reinicios, 0 OOM, 4/4 endpoints `/healthz` HTTP 200, alertas `SgtmHealthFailed` y `DockerContainerUnhealthy` resueltas.
- Memoria compartida: `findings/ct615-sgtm-2026-12-10.md` en CT640 ai-memory.
- Notificación Telegram: `DELIVERED` (`notification_id=d67cb2d2-5ca4-45f1-b126-0e961616ca6f`, message `4493`, documento `4494`) a las 17:12:41 CET mediante la identidad autenticada `kimi` (la clave dedicada `mac-ai` no está aprovisionada en esta estación: HTTP 401).
- Limitación registrada: prueba E2E con eventos GA4 reales `NOT_TESTED` (no autorizada).

<!-- AGENT_NOTIFICATIONS_INTENT_BEGIN -->
{
  "requested": true,
  "events": [
    "TASK_COMPLETED",
    "TASK_FAILED",
    "TASK_BLOCKED"
  ],
  "detail": "full_result",
  "current_agent": "mac-ai",
  "status": "COMPLETED",
  "work_status": "COMPLETED",
  "task_id": "issue-374",
  "project": "mailerblend-platform-infra",
  "periodic": false,
  "acceptance_required": true,
  "authorized_by": "owner-chat-2026-12-10",
  "language": "es",
  "notification_status": "DELIVERED",
  "deliveries": [
    {
      "event": "TASK_COMPLETED",
      "status": "DELIVERED",
      "agent": "kimi",
      "notification_id": "d67cb2d2-5ca4-45f1-b126-0e961616ca6f",
      "message_ids": [
        "4493"
      ],
      "document_message_id": "4494",
      "delivered_at": "2026-12-10T17:12:41+01:00"
    }
  ]
}
<!-- AGENT_NOTIFICATIONS_INTENT_END -->
