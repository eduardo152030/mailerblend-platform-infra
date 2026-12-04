# Runbook candidato — rollback y recuperación de LSS QA

> El runtime LSS está activo, pero el rollback completo sigue **NO EJECUTADO**.
> Preserva Sistenovo y los datos necesarios para investigación. No autoriza borrar
> volúmenes, restaurar la base estable ni reset. Aplica la
> [política compartida CT637](../../runbooks/CT637-SHARED-QA.md).

## Estrategia

El cambio debe ser aditivo: retirar el proyecto LSS devuelve el servicio sin tocar
API/UI/GoTrue estables. Un rollback SQL destructivo de migración 28 solo se usa en
rehearsal desechable. En una base candidata con actividad posterior se aplica la
limitación de #244: rollback completo rechazado; recuperación forward-only.

## 1. HALT y evidencia

1. Cerrar ingress LSS (loopback/CT610 si estaba habilitado), no el 18443 estable.
2. Detener E2E, n8n y worker para impedir nuevas acciones. No ejecutar workflows.
3. Registrar timestamp, SHA/manifiesto, contenedores, imágenes, contadores de red,
   health y métricas sanitizadas. No exportar secretos ni payloads.
4. Capturar logs de error redacted y estado de migraciones/ledger sin registros
   personales. Clasificar fallo: red, capacidad, CRM, worker, observabilidad o datos.

## 2. Rollback de aplicación LSS

1. Confirmar proyecto `lss-integrated-qa` y nombres `lss_*`; cualquier referencia a
   `sistenovo-crm-qa` o `sistenovo-crm-qa_qa_postgres` es HALT.
2. Detener y retirar solo contenedores LSS mediante `lifecycle.py` y los comandos exactos de [QA-LIFECYCLE-RUNBOOK.md](QA-LIFECYCLE-RUNBOOK.md); volúmenes conservados por defecto.
   Conservar volúmenes por defecto para diagnóstico y posible forward fix.
3. Retirar router/reglas/tabla `lss_qa_isolation` y targets exclusivamente LSS con
   el cambio autorizado correspondiente. No restaurar un firewall completo antiguo
   si hubo cambios posteriores; no reiniciar Docker.
4. Verificar Sistenovo: mismos 10 contenedores, mismo volumen, 18443, salud de
   captación, atribución, conversiones, Mailpit y autenticación. Verificar CT610
   8085/9100 y que los targets estables siguen UP.
5. Confirmar que no quedan puertos 18097/18098/15679/15680 ni bridge `lssqa-edge`.
6. Conservar imágenes anteriores y manifiesto hasta cierre de incidencia.

## 3. Recuperación de datos candidatos

- Si no hubo actividad posterior y el ensayo autorizó rollback SQL, restaurar en
  una instancia desechable y comparar constraints/conteos sintéticos antes de
  cualquier sustitución. No restaurar directamente sobre `sistenovo_qa`.
- Si existe ledger/lifecycle posterior a migración 28, no ejecutar el rollback
  completo. Detener escritores, preservar backup y aplicar corrección forward-only
  revisada. Conservar historia reclasificada `UNVERIFIED`.
- La recuperación de n8n exige base, definiciones sanitizadas y encryption key del
  almacén protegido. Una key ausente hace BLOCKED la recuperación de credenciales;
  nunca se imprime ni se genera una key distinta para fingir éxito.
- Redis y mocks se reconstruyen; no son fuente de verdad. Resultados E2E se conservan
  como evidencia, no como base transaccional.

## 4. Reset y borrado

El reset de volúmenes LSS es independiente del rollback y requiere autorización
explícita con nombre de proyecto/volumen y backup verificado. El rehearsal sí puede
eliminar su volumen anónimo después de verificar `name: lss-migration-rehearsal`.
Nunca usar `docker compose down -v`, `docker volume rm`, `prune` o `DROP DATABASE`
con comodines o sobre el proyecto Sistenovo.

## 5. Criterios de cierre

- Sistenovo estable y monitoring conservan disponibilidad y revisiones previas.
- Cero tráfico LSS residual y cero workflows activos.
- Datos necesarios preservados; restore/rollback ensayado en entorno desechable.
- Segunda verificación sin efectos colaterales; evidencia enlazada al PR/incidencia.
- Riesgo residual y siguiente acción aprobados por PO. Un rollback técnico no cierra
  #192/#240 ni los criterios de aceptación Wave 1 pendientes.
