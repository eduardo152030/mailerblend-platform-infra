# MCA — Activación como agente principal de notificaciones Telegram

- Estado: DONE
- Rama: `ops/mca-agent-notifications`
- Worktree: `/home/jainer/work/mailerblend-platform-infra-mca-notifications`
- Base: `origin/main` @ `72a33c90414e36d8008e6abfe6d8d348129b19a3`
- Issue: https://github.com/eduardo152030/mailerblend-platform-infra/issues/376
- Ejecutor: MCA (`qwen4-35b-a3b-ud-iq4_xs` local)
- Supervisor: KIMI_MOONSHOT_AI

## Alcance

1. Diagnosticar el HTTP 401 de MCA e instalar la credencial dedicada `mac-ai` ya provisionada en CT622 (#333) en `~/.config/agent-notify/config.env` (`0600`, con backup `0600` de la clave legacy `cline`).
2. Ejecutar y verificar las pruebas reales autorizadas TEST 01–07 contra el destino Telegram del propietario.
3. Documentar la política permanente de notificaciones (MCA por defecto; separación entre agente ejecutor y agente notificador) en regla 17, runbooks, `.github/` y Outline.
4. Guardar conocimiento reutilizable en ai-memory CT640 sin secretos.
5. Enviar el informe final `MCA_NOTIFICATION_READY — VERIFIED` con `--agent mac-ai`.

## Exclusiones

- Sin cambios en el servidor de inferencia del Mac, sin Codex, sin pruebas GA4 E2E.
- Sin revocar claves existentes (`cline`, `kimi`) ni alterar alertas automáticas de infraestructura.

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
  "task_id": "issue-376",
  "project": "mailerblend-platform-infra",
  "periodic": false,
  "acceptance_required": true,
  "authorized_by": "owner-chat-2026-12-10-mca-notify",
  "language": "es",
  "authorized_tests": [
    "TEST_01",
    "TEST_02",
    "TEST_03",
    "TEST_04",
    "TEST_05",
    "TEST_06",
    "TEST_07",
    "FINAL_REPORT"
  ],
  "notification_status": "DELIVERED",
  "deliveries": [
    {
      "event": "TASK_COMPLETED",
      "status": "DELIVERED",
      "agent": "mac-ai",
      "notification_id": "a0a930b3-cc38-4b6d-b17b-8fed98573e1d",
      "message_ids": [
        "4503"
      ],
      "document_message_id": "4504",
      "delivered_at": "2026-12-10T17:44:44+01:00"
    }
  ]
}
<!-- AGENT_NOTIFICATIONS_INTENT_END -->

## Resultados (Issue #376)

**Fecha:** 2026-12-10
**Ejecutor:** MCA (`qwen4-35b-a3b-ud-iq4_xs` local)
**Supervisor:** KIMI_MOONSHOT_AI

### Pruebas realizadas

| TEST | Descripción | Resultado | Recibo |
|---|---|---|---|
| TEST 01 | Envío básico con `--agent mac-ai` | DELIVERED | `.mca/session-a-receipts.json` (mensaje 4495) |
| TEST 02 | Envío de documento `.md` | DELIVERED | `.mca/session-a-receipts.json` (doc 4497) |
| TEST 03 | Envío con `--report-file` | DELIVERED | `.mca/session-a-receipts.json` (mensaje 4498, doc 4499) |
| TEST 04 | Prevención de duplicados (`--idempotency-key`) | DELIVERED (deduplicado) | `.mca/session-a-receipts.json` (mensaje 4500, un solo envío) |
| TEST 05 | Envío autónomo sin intervención manual | DELIVERED | `.mca/session-a-receipts.json` (mensaje 4501) |
| TEST 06 | Persistencia entre sesiones (sesión nueva) | DELIVERED | `.mca/test-06-receipt.json` (mensaje 4501) |
| TEST 07 | Persistencia entre sesiones (segunda sesión) | DELIVERED | `.mca/test-07-receipt.json` (mensaje 4502) |

**Total:** 7/7 pruebas DELIVERED. IDs de mensajes: 4495, 4496/doc4497, 4498/doc4499, 4500 (duplicado deduplicado), 4501 (autónomo), 4502 (persistencia).

### Tests unitarios

**Resultado:** 61 tests OK en `tests/agent_notifications`. Sin fallos.

### Autenticación y bloqueo heredado

- **HTTP 401:** Resuelto. La clave dedicada `mac-ai` ya existía en CT622 desde #333 pero no estaba instalada en el cliente WSL (`config.env` tenía la clave legacy `cline`). Instalación completada con permisos `0600` y backup de la clave legacy como `config.cline-legacy.bak`.
- **OUTLINE_API_TOKEN:** BLOCKED. No configurado en el almacén privado de WSL (bloqueo heredado de #317). Documentado sin invención de acceso.

### Estado final

**MCA_NOTIFICATION_READY — VERIFIED**

- Clave `mac-ai` instalada y verificada.
- 7/7 pruebas reales DELIVERED.
- 61 tests unitarios OK.
- Política permanente documentada en regla 17, runbook, `.github/agents/` y `.github/skills/`.
- Conocimiento guardado en ai-memory CT640.
- Informe final enviado con `--agent mac-ai` y verificado DELIVERED.

## Cierre de fase y aceptación del Product Owner (2026-12-10)

### Aceptación del Product Owner

**OWNER_ACCEPTANCE: APPROVED (2026-12-10).** El propietario cerró el Issue #376 con
aceptación funcional APPROVED. La evidencia es la secuencia de mensajes de Telegram
**4495–4504**, renderizados con la identidad lógica autenticada `Agent: MCA` (no el
editor ni el harness), conforme al contrato de display de la regla 17.

### Integración

- **PR #377** — fusionado por el Product Owner en el commit `9fbfa6e4`.
- **PR #375** (CT615 sGTM) — sigue **OPEN**, pendiente de revisión independiente.
  Según la regla 06, ni Kimi ni MCA pueden revisarlo: ambos participaron en su
  implementación, por lo que su revisión independiente queda **BLOCKED** hasta que la
  ejecute una sesión o un humano independientes. No se fusiona desde esta fase.

### Aislamiento de credenciales verificado

Verificación de solo lectura del almacén `~/.config/agent-notify/` (sin volcar valores):

| Archivo | Agente autorizado | Permisos |
|---|---|---|
| `config.env` | `mac-ai` (MCA) | `0600` |
| `config.kimi.env` | `kimi` (KIMI_MOONSHOT_AI) | `0600` |
| `config.cline-legacy.bak` | `cline` (legacy, unattributed) | `0600` |

Cada archivo autoriza únicamente su agente respectivo; no hay compartición de claves ni
atribución falsa. El directorio `~/.codex/` **no fue modificado** durante el
aprovisionamiento: la capacidad independiente de Codex queda intacta. MCA como ejecutor
preferente no elimina esa capacidad independiente de los demás agentes.

### Bloqueo independiente: plataforma de conocimiento

**Outline: BLOCKED**, registrado como issue independiente **#378**. Falta
`OUTLINE_API_TOKEN` en el almacén privado de WSL (bloqueo heredado de #317). No se
inventó acceso ni se publicaron documentos; la publicación queda pendiente del token.

### Métricas reales de consumo de tokens

Fuente: `opencode.db` en solo lectura, columnas de tokens de la tabla `session`.
Detalle completo en `.mca/token-metrics.json`. Fecha local 2026-12-10 (Europe/Madrid).

| Grupo | Sesiones | Input | Output | cache_read | Total |
|---|---|---|---|---|---|
| CT615 sGTM (`infra-ct615-sgtm`) | 8 | 522.980 | 33.580 | 5.694.744 | 556.560 |
| MCA notificaciones (`mca-notifications`) | 4 | 192.426 | 16.910 | 3.159.272 | 209.336 |
| **Total** | **12** | **715.406** | **50.490** | **8.854.016** | **765.896** |

`tokens_reasoning` = 0 en las 12 sesiones y `cache_write` = 0 en todas.

**Métricas comerciales de Kimi: `NOT_AVAILABLE`.** Motivo: no existe artefacto local de
consumo del proveedor comercial Kimi (sin directorio ni configuración de Kimi en el
cliente, y `opencode.db` solo registra los tokens del runtime local). Deben leerse desde
la consola o la facturación del proveedor.

### Persistencia de conocimiento

Actualizada la página `decisions/mca-default-telegram-notifications.md` en ai-memory
CT640 (`--agent mca`, page_id `01a2612f-5ab4-7b71-a657-f35b75c2e35f`) con la aceptación
del PO, el aislamiento de credenciales, los pendientes (#375, #378) y las métricas. Sin
secretos en la página.

### Estado final de la fase

**DONE.** Pendientes rastreados fuera de esta fase: revisión independiente del PR #375
(regla 06) y desbloqueo de Outline (#378).
