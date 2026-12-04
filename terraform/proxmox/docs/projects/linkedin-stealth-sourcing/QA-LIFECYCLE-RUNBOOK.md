# Lifecycle seguro LSS Compose — CT637

Estado actual: runtime `lss-integrated-qa` desplegado y aislado; la evidencia de
activación está en [LSS OCI Distribution](../../roadmap/planes/LSS-OCI-DISTRIBUTION.md).
La operación común parte del [runbook compartido CT637](../../runbooks/CT637-SHARED-QA.md).
Las nuevas versiones y cargas conservan sus gates y autorización; esta evidencia
no concede permiso para redesplegar ni completa la aceptación funcional/productiva.

## Contratos obligatorios

`services/infra-sistenovo-qa/lss/lifecycle.py` exige en cada operación proyecto, Compose file, project directory y env file privado no symlink/modo 0600. Imprime sin secretos los servicios/redes/volúmenes esperados antes de actuar.

| Proyecto | Archivo | Servicios | Redes | Volúmenes |
|---|---|---|---|---|
| `lss-integrated-qa` | `compose.yml` | crm-postgres, n8n-postgres, auth, crm-api, crm-ui, n8n, signals-worker, redis, mailpit, mock-providers, result-init, result-exporter, router, e2e-runner | lss-integrated-backend, lss-integrated-edge | lss_crm_postgres, lss_n8n_postgres, lss_n8n_home, lss_qa_results |
| `lss-migration-rehearsal` | `compose.rehearsal.yml` | postgres | lss-migration-rehearsal_rehearsal | lss_rehearsal_pg |

Protegidos: `sistenovo-crm-qa`, `lxc-monitoring`, `sistenovo-crm-qa_qa_postgres` y cualquier otro proyecto. No hay opción para operarlos.

## Preflight y dry-run

Desde el directorio `lss` versionado, con env privado ya provisionado fuera de Git:

```bash
LSS_DIR=/ruta/absoluta/services/infra-sistenovo-qa/lss
ENV_FILE=/ruta/privada/lss-integrated.env
python3 "$LSS_DIR/lifecycle.py" describe --project lss-integrated-qa \
  --compose-file "$LSS_DIR/compose.yml" --project-dir "$LSS_DIR" --env-file "$ENV_FILE"
python3 "$LSS_DIR/lifecycle.py" up --project lss-integrated-qa \
  --compose-file "$LSS_DIR/compose.yml" --project-dir "$LSS_DIR" --env-file "$ENV_FILE" --dry-run
```

El dry-run no contacta Docker. En la ejecución autorizada se omite únicamente `--dry-run`; el wrapper fija `docker compose --project-name/--project-directory/--env-file/--file` y `up --no-build --detach`.

## Operaciones

- `ps`: estado solo del proyecto identificado.
- `up`: integrado sin E2E por defecto; `--profile e2e` activa el runner on-demand y adquiere `/tmp/lss-qa-heavy.lock` no bloqueante.
- `up` en rehearsal usa el mismo lock: E2E y rehearsal nunca son concurrentes; conflicto = HALT, no espera indeterminada.
- `stop`: detiene solo el proyecto; no borra contenedores/volúmenes.
- `down`: retira solo contenedores/redes del proyecto y **conserva volúmenes por defecto**.

Rollback integrado autorizado:

```bash
python3 "$LSS_DIR/lifecycle.py" down --project lss-integrated-qa \
  --compose-file "$LSS_DIR/compose.yml" --project-dir "$LSS_DIR" --env-file "$ENV_FILE"
```

Borrado rehearsal, solo con autorización de datos desechables y backup/evidencia previos:

```bash
python3 "$LSS_DIR/lifecycle.py" down --project lss-migration-rehearsal \
  --compose-file "$LSS_DIR/compose.rehearsal.yml" --project-dir "$LSS_DIR" --env-file "$REHEARSAL_ENV" \
  --delete-data --approve-disposable-data lss-migration-rehearsal:lss_rehearsal_pg
```

No existe borrado de datos del proyecto integrado mediante este wrapper.

## Prohibiciones y HALT

Nunca `docker system/volume/network prune`, `docker rm` sin scope, Compose down sin los cuatro identificadores, `down -v` integrado/estable, flush global de firewall, restart Docker, sockets Docker/containerd en aplicaciones, privileged o host networking. Cualquier identidad inesperada, permiso de env inseguro, lock ocupado, nombre protegido o volumen no reconocido aborta antes de Docker.

Validación local: `python3 -m unittest tests.crm.test_lss_wave2_qa -v`; incluye negativos de targeting, borrado y lock. La validación local por sí sola no acredita Docker Engine, redes o idempotencia; para el runtime se reutiliza la evidencia ejecutada enlazada arriba y se revalida el contexto cuando cambie materialmente.
