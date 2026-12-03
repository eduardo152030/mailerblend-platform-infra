# LSS Wave 3 — KB read-only queries #202

Estado: IN PROGRESS local; candidato probado, sin despliegue ni revisión independiente.

Resultado 03/12/2026: 6 tests #202 y suite completa **66 passed, 0 failed, 0 skipped**, PostgreSQL 16 local desechable, TCP desactivado. Log `/tmp/lss-kb-202-full-no-skip.log`. No se ejecutó contra CT637 y #202 no se cierra por código local.

- Rama/worktree: `fix/lss-kb-read-only-202`, `/home/jainer/work/mailerblend-platform-infra-lss-kb-202`.
- Base/inicio `implementation`: `e8b2f7088598fccf5cc1824d2c4700a5051eead3`.
- Issue #202; Epic #176; root #173. Sin dependencias nativas.
- Sesión de implementación actual; requiere revisión independiente separada.

## Alcance y aceptación

GET `/knowledge-base/queries/{pack}` será preview sin escrituras y con `reserve=false`/`persist_generated=false` por defecto; pedir esas mutaciones por GET devuelve 400 y dirige a POST.

POST autenticado de editor para generar/reservar. `Idempotency-Key` obligatorio, digest del request, respuesta persistente para replay exacto y 409 si la key cambia de payload. Historial y generated KB usan conflict-do-nothing para evitar duplicados concurrentes. Migración 28 queda intacta; nueva migración aditiva 29 guarda requests. Rollback solo sin actividad y nunca borra historial de queries.

Pruebas: statement spy para GET, auth/key/payload negativos, replay, concurrencia, migración/repetición/rollback y suite CRM completa sin skips con PostgreSQL 16 desechable. No producción, datos reales ni actividad LinkedIn.
