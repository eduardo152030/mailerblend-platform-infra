# Runbook de despliegue aislado de LSS QA en CT637

> El runtime inicial ya está desplegado; consulta la
> [evidencia OCI](../../roadmap/planes/LSS-OCI-DISTRIBUTION.md) y el
> [runbook compartido](../../runbooks/CT637-SHARED-QA.md). Este procedimiento
> regula nuevas versiones y no concede permiso para redesplegar. Cada candidato
> conserva las puertas aplicables de plan, artefactos, capacidad, ventana,
> backup/restauración, firewall, revisión y despliegue autorizado.

## 1. Entradas y aborto

- PR de preparación revisado; #244/#245 aprobados para el candidato exacto, no
  necesariamente para producción. SHAs, digests y manifiesto `lss-qa-manifest.json`.
- #192 satisfecho para todos los artefactos que se vayan a ejecutar; workflow
  export sanitizado, inactivo y versionado; fixture y migración identificados.
- Endpoint injection del worker revisada; si falta, omitir worker y marcar sus
  pruebas BLOCKED. Nunca sustituir mocks por Google real.
- Profile B aprobado, capacidad PVE/local-lvm revalidada y una sola carga pesada.
- Backup CT637 actual verificado y restauración aislada ensayada. HALT si no existe.
- `hostname=infra-sistenovo-qa`, VMID 637 e IP esperada confirmados. DHCP sigue
  siendo un riesgo: no editar DNS/reglas si cambia la IP sin reconciliar inventario.

## 2. Protección previa

Con mecanismos versionados y en la ventana autorizada:

1. Inventariar config, imágenes por digest, IDs, redes, volúmenes, puertos, rutas,
   reglas y revisiones sin imprimir entornos. Guardar manifiesto y checksums.
2. Proteger `sistenovo-crm-qa_qa_postgres` y el runtime; realizar dump consistente,
   TOC, checksum y copia off-host cifrada. No usar snapshot PVE como única prueba.
3. Verificar salud estable y flujos sintéticos de captación/atribución/offline.
4. Confirmar ≥8 GiB libres y ≥1 GiB RAM disponible sin contar swap. HALT si no.
5. Cargar artefactos OCI sin `docker system prune`; comprobar digest/plataforma.

## 3. Render y aislamiento previo

El archivo privado de secretos se genera fuera de Git, modo 0600, con valores
sintéticos únicos. El empaquetador valida que toda imagen sea `@sha256:<64 hex>`.
El `.env` no se copia a evidencias ni se imprime con `docker compose config`.

1. Renderizar a un archivo privado y revisar solo nombres/redes/volúmenes/imágenes.
2. Validar que el proyecto sea exactamente `lss-integrated-qa`; si aparece
   `sistenovo-crm-qa` o `qa_postgres`, HALT.
3. Aplicar únicamente el cambio de red aprobado tras ensayo namespace. Verificar
   primero NET-05…13 y FORWARD/DOCKER-USER/IPv6. HALT ante cualquier fuga.
4. Levantar PostgreSQL y ejecutar inicializadores idempotentes revisados para
   roles/bases LSS. No montar `/docker-entrypoint-initdb.d` sobre el volumen estable.
5. Aplicar secuencia CRM explícita en `lss_crm_qa`; migración 28 se prueba antes
   en rehearsal y solo se promueve con evidencia y backup de la base candidata.

## 4. Arranque por fases

1. `crm-postgres`, `n8n-postgres`, `redis`, `mock-providers`, `mailpit`.
2. `auth`, `crm-api`, `crm-ui`, `n8n`, `signals-worker`, `result-exporter`.
3. `router`, todavía solo loopback. No cambiar CT109 ni DNS.
4. Comprobar healthchecks, revisiones y ausencia de puertos externos adicionales.
5. Ejecutar smoke y E2E con `--profile e2e --rm`; revisar result exporter y journal.
6. Ejecutar `WAVE1-QA-ACCEPTANCE.md` y regresiones Sistenovo estables/candidatas.
7. Activar overlay monitoring solo con autorización y regla CT610 específica.
8. Ejecutar segunda provisión sin cambios: no debe recrear volúmenes, borrar datos,
   duplicar reglas ni reiniciar Sistenovo.

Los comandos concretos usan exclusivamente `services/infra-sistenovo-qa/lss/lifecycle.py`
y el [runbook de lifecycle](QA-LIFECYCLE-RUNBOOK.md), que fija proyecto, archivo,
directorio, env, servicios/redes/volúmenes y lock de cargas pesadas. No se autorizan
comandos SSH imperativos en CT637. `compose.yml` no es por sí mismo un instalador;
el runtime activo no elimina la obligación de validar cada nuevo candidato con engine,
aislamiento y evidencia.

## Gates A–E

A exige HEAD/base/CI/revisión y artefactos reproducidos; B manifiesto + baseline
funcional + backup/off-host/restore; C capacidad + plan update-only + PO/ventana;
D despliegue aditivo con aislamiento efectivo; E rehearsal, suites, E2E, regresión,
observabilidad, recursos y cleanup LSS. El plan inicial era 1 add por no cargar el
state; la sección siguiente documenta su reconciliación. Ningún gate se marca PASS por documentación.

## Gate C reconciliado — preparación actual

El state autoritativo está en el checkout original, lineage `cd02930a-27db-2a1c-0843-b7caa4a20f7a`, serial 321, y ya contiene CT637. No se importa ni copia a otra autoridad. Desde este módulo, con los inputs privados existentes:

```bash
terraform plan -input=false -parallelism=1 -refresh=false \
  -state=/home/jainer/work/mailerblend-platform-infra/terraform/proxmox/terraform.tfstate \
  -var-file=terraform.tfvars \
  -var-file=/tmp/lss-ct637-existing-bootstrap/bootstrap.tfvars.json \
  -var-file=inventory/ct637-profile-b.proposed.tfvars.json \
  -target='proxmox_virtual_environment_container.svc["infra-sistenovo-qa"]' \
  -out=/tmp/lss-ct637-profile-b-reconciled.tfplan
```

Resultado observado: `0 add/1 change/0 destroy`, update in-place, CPU 3→4,
RAM 3072→6144, swap 1024→2048, tags sin cambios. Hash
`7b65323d2b95a7e6374d479c7ade91314a20decde00e8fd6d29a6aaf18f540da`.
No aplicar desde este documento. Requiere revisión independiente, Gate B, capacidad
revalidada y autorización PO de ventana. Las dos ejecuciones históricas avanzaron
serial 321→325 por refresh/check metadata sin cambiar recursos CT637; por eso el
comando actual incluye `-refresh=false`. No se hizo rollback manual del state.

Disco sigue en `ignore_changes`: ejecutar solo tras autorización específica
`python3 services/infra-sistenovo-qa/resize-profile-b.py --execute --acknowledge
CT637-PROFILE-B-NO-SHRINK --backup-receipt <receipt>`; primero sin `--execute` para
preflight. Exige receipt Gate B, thin-pool seguro, identidad del manifiesto y mismo
PID/containers. Resultado esperado 15→30 GiB, `changed=true`; si ya es 30 GiB,
`changed=false`. Cualquier mismatch/parcialidad = HALT, nunca shrink. No reinicia.

## 5. Perfiles y limpieza

- Base: servicios LSS necesarios para aceptación integrada.
- `e2e`: runner efímero; conservar solo métricas/artefactos sanitizados.
- `rehearsal`: archivo/proyecto separado, una ejecución cada vez.
- `monitoring`: exposición CT610 propuesta, no habilitada por defecto.

Al finalizar, detener E2E/rehearsal y conservar o detener base según ventana. No
ejecutar `down -v` sobre el proyecto estable. No eliminar imágenes de rollback.

## 6. Aceptación y HALT

HALT inmediato por acceso a producción/provider/LinkedIn, SMTP externo, escritura
fuera de bases LSS, OOM, degradación Sistenovo, artefacto sin digest, error de
migración no reconciliado o fallo de rollback. Conservar evidencia y ejecutar
`QA-ROLLBACK-RUNBOOK.md`. QA aceptado exige resultados completos, revisión
independiente y PO; producción requiere otra autorización y otro plan.
