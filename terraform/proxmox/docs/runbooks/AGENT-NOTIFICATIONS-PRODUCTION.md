# Agent Notifications · despliegue productivo controlado

- **Issue:** #314 · **Merge:** `0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5`
- **SHA aprobado:** `89093bc281fc81b1c0d353b5f643555705b19bdb`
- **Árbol aprobado/main:** `38af3efb8fc20c118cb45e50aec616f655de442f` (idéntico)
- **Estado:** `DONE`; `OWNER_ACCEPTANCE_PASS` confirmado por PO para Telegram 4430/documento 4431. Issue #314 cerrado.
- **Alcance:** Cline/Kimi únicamente. Codex/OpenCode permanecen en #316.

## Referencias inmutables

- Imagen a construir: `eva-backend:sha-0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5`.
- Imagen rollback EVA observada: `sha256:aa054e4001f73fc2b3a62ea1e347b3701e2e9f01afeeae9d5678e095df058fdb`.
- Migración `016-agent-notifications.sql`: SHA256 `804dad9fbfdc70d6d171eaea1f81347017360b3595ecb72c1f7cb6bf557c37e7`.
- Workflow inactivo: SHA256 `8e3d335fe77c67018adff540efdcc0426e0c034ea1cd437543fc84b9ec2aa87d`.
- Paquete local: `/home/jainer/.cache/agent-notifications/0c9097fd-source.tar.gz`, SHA256 `a97411763300d6f386d50dc771274ae3f7c72fbcf8dd464b4dfd0fd608f3deaf`.

## Preflight read-only · 2026-12-08

- CT622: API/PostgreSQL saludables; 14 GiB libres; esquema `agent_notifications` ausente; configuración de agentes ausente. Hay tres usuarios Telegram registrados: **el PO debe designar explícitamente uno**; no se selecciona automáticamente.
- CT619: n8n/PostgreSQL activos; URL `https://infra-pulpo.mailerblend.com`; workflow de agentes ausente. Se requieren `N8N_API_KEY` y credencial Header Auth dedicada, sin usar secretos de otro workflow.
- CT610: Prometheus 3.12.0/promtool disponibles; scrape y reglas de agentes ausentes.
- WSL: CLI instalada desde el merge. `/home/jainer/.config/agent-notify/{production-secrets.env,config.env,config.kimi.env}` tienen modo 0600; contienen gateway, monitoring y claves Cline/Kimi, todavía **no provisionados** en servidores. Owner=`PENDING_OWNER_SELECTION`.
- Outline: bloqueado hasta credencial Content Agent autorizada con escritura. Git conserva toda la documentación.

## Secuencia de apply · requiere autorización específica

### 1. Baseline y backup restaurable

1. Registrar IDs/digests, health, workflows activos, targets Prometheus y volúmenes. Detener si difieren del preflight.
2. Crear directorio privado en `/mnt/storage/agent-notifications/<UTC>` y copia externa cifrada. Guardar Compose/.env EVA y n8n sin imprimir secretos, configuración Prometheus y workflow n8n actual.
3. `pg_dump -Fc` de EVA y n8n; verificar con `pg_restore --list`, checksums y restauración funcional en PostgreSQL aislado CT637. Un checksum solo no basta.
4. Exportar imagen EVA rollback con `docker save`; preservar datos, uploads, persona y volúmenes. No ejecutar prune ni limpieza heredada.

### 2. Imagen y migración aditiva

1. Transferir el paquete verificado a un worktree limpio CT622 del commit de merge; ejecutar `prepare-image.sh --commit 0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5` y registrar `IMAGE_ID`.
2. Mantener `AGENT_NOTIFICATIONS_ENABLED=false` hasta completar validación.
3. Aplicar `016-agent-notifications.sql` con `psql`, una sola vez, después del backup. Verificar tablas/índices y que objetos EVA previos siguen presentes. No hay `DROP` ni cambios destructivos.

### 3. Secretos y API/worker

1. Instalar en `.env` privado: imagen SHA-40, gateway, monitoring, owner designado y mapa JSON **solo Cline/Kimi**. `AGENT_NOTIFICATIONS_REQUIRE_PINNED_IMAGE=true`.
2. Desplegar API con la imagen nueva y feature desactivada; validar `/health` previo y rutas internas sin activar tráfico.
3. Habilitar configuración, iniciar solo perfil `agent-notifications`; validar worker heartbeat, `/internal/agent-notifications/v1/health` y Bearer monitoring inválido=401.
4. Conservar imagen anterior y configuración para rollback; no borrar outbox aceptado.

### 4. n8n inicialmente inactivo

1. Crear/recuperar credencial Header Auth dedicada usando gateway privado. No registrar su valor.
2. Ejecutar `deploy-workflow.py` **sin `--activate`**, con backup y credencial ID. Comprobar nombre, versión y `active=false`.
3. Activar workflow solamente después de API/worker/DB saludables y autorización de activación incluida en el apply.

### 5. Prometheus existente

1. Instalar únicamente monitoring token en `/etc/prometheus/secrets/eva-agent-notifications-monitoring`, propietario/modos mínimos.
2. Instalar scrape/reglas versionados; `promtool check config` y `check rules`; recargar solo si ambos PASS.
3. Validar target UP, métricas, alertas y recuperación. No crear otro stack ni modificar targets ajenos.

## Rollback sin pérdida de aceptadas

1. Desactivar workflow n8n y detener worker; conservar PostgreSQL/outbox y evidencias.
2. Restaurar imagen/configuración EVA anterior y feature desactivada; validar EVA previo.
3. Revertir scrape/reglas y credencial dedicada; restaurar configuración Prometheus con promtool.
4. Mantener migración aditiva y filas aceptadas. Restaurar dump completo solo con autorización separada, porque puede perder escrituras posteriores.
5. Reanudar solo reconciliando estados; `DELIVERY_UNKNOWN` nunca se reintenta ciegamente.

## Actualización del registry de identidades / entregas en vuelo (issue #333)

El worker persiste `next_chunk_index` y recalcula `render()` en cada claim;
si el rendering cambiara a mitad de una fragmentación (cambio de override o
imagen), los límites de los fragmentos podrían desplazarse. Garantía
operativa:

1. El registry viaja dentro de la imagen pinned por SHA
   (`AGENT_NOTIFICATIONS_REQUIRE_PINNED_IMAGE=true`), por lo que un reinicio
   del worker reproduce exactamente el mismo rendering (tests de
   determinismo y continuación de fragmentos en `tests/agent_notifications/test_identity.py`).
2. Antes de cualquier despliegue que cambie código o registry: detener el
   worker (`compose stop worker`), drenar la cola
   (`eva_agent_notifications_queue_depth == 0` en `/metrics`) y solo entonces
   sustituir la imagen y rearrancar. Así no quedan notificaciones
   fragmentadas en vuelo durante el cambio.
3. El override `AGENT_NOTIFICATIONS_IDENTITY_REGISTRY` nunca se edita en
   caliente con tráfico pendiente: primero drenar, luego cambiar, luego
   validar el arranque (fail-closed ante registry inválido).
4. Registros históricos: la DB conserva el ID crudo autenticado; cambiar el
   registry solo altera el display en entregas futuras, nunca reescribe el
   historial ni las garantías de entrega existentes (idempotencia, recibos,
   dedup por ocurrencia, opt-in).

## Aceptación productiva · gate posterior

Tras despliegue estable y autorización específica de una prueba real, usar exactamente la instrucción natural aprobada:

> Realiza una comprobación de salud de EVA y, cuando termines, envíame el resultado completo por Telegram.

No incluir el comando CLI. Exigir tarea real, intent persistida, n8n→EVA, DELIVERED, message_id, informe completo, confirmación humana PO, target UP, outbox sin pendientes inesperados y ausencia de regresiones. #314 no se cierra antes de esta aceptación.

## Autorización requerida ahora

El PO debe indicar: (a) usuario Telegram propietario entre los registrados, (b) permiso para backup/apply en CT622, CT619 y CT610 con el alcance anterior y workflow activado solo al final, y (c) provisión autorizada de `N8N_API_KEY`. Esta autorización no incluye mensajes reales; Phase 4 se solicitará después del despliegue estable.
