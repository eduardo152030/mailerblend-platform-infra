# LSS QA en CT637

CT637 es el **Official Shared QA Environment**; consulta la
[política y operación común](../../../docs/runbooks/CT637-SHARED-QA.md).

**Estado actual:** `lss-integrated-qa` está desplegado y aislado, con redes,
volúmenes, bases, credenciales y configuración propios. La lectura estricta del
04/12/2026 observó 12 contenedores activos; `lss-migration-rehearsal` tenía uno.
La activación y pruebas ejecutadas constan en
[LSS OCI Distribution](../../../docs/roadmap/planes/LSS-OCI-DISTRIBUTION.md).
No forma parte de `sistenovo-crm-qa` ni utiliza su base persistente.

Las descripciones históricas de «candidato no instalado» quedan superadas por esa
evidencia, sin alterar los documentos históricos. El smoke/E2E y aislamiento PASS
no completan CRM-01…13, WRK-01…07 ni SIS-01…10 ni la aceptación productiva.

- `compose.yml`: proyecto `lss-integrated-qa`, redes/volúmenes/credenciales propios,
  imágenes obligatorias por digest y puertos solo loopback.
- `compose.rehearsal.yml`: PostgreSQL desechable para migraciones, proyecto aparte.
- `mock_provider.py`: providers sintéticos y métricas; no contiene automatización
  de LinkedIn. Su endpoint negativo registra y rechaza el intento.
- `e2e_smoke.py`: smoke hermético de mocks y CRM readiness; no sustituye la matriz
  completa #232/#235 ni las pruebas Wave 1.
- `package_artifacts.py`: manifiesto determinista fuente→tag/digest y checksums.
- `isolation.nft`: candidato que no hace flush global ni toca reglas estables.
- `lifecycle.py`: wrapper con identidad explícita, protección Sistenovo, volúmenes
  conservados, borrado rehearsal con acknowledgment y lock E2E/rehearsal.
- `router.conf`, `monitoring/`: ingress loopback y fragmentos no instalados.

## Validación local

Desde `terraform/proxmox`:

```bash
python3 -m unittest tests.crm.test_lss_wave2_qa -v
python3 -m py_compile services/infra-sistenovo-qa/lss/*.py
```

No usar `docker compose --env-file ... config` en logs compartidos: expande
secretos. La validación segura debe redactar valores o limitarse a nombres.

## Build local de mocks/E2E

`mock.Dockerfile` exige `PYTHON_IMAGE=<repo>@sha256:<64 hex>` y
`SOURCE_REVISION=<commit de 40 hex>`. Construir dos veces desde checkouts limpios,
exportar OCI y comparar digest/manifiesto/SBOM. El resultado se referencia como
`LSS_MOCK_IMAGE`/`LSS_E2E_IMAGE`; no se usa `latest`.

Esta rama dependiente #192 añade Dockerfile/lock con hashes para CRM API y
Signals Worker, conserva las bases/lock de CRM UI y registra n8n/PostgreSQL/Redis
en `upstream-artifacts.json`. El Compose del worker exige imagen inmutable y ya no
instala al arrancar. La automatización browser legacy queda fuera de artefactos
soportados. Las definiciones no prueban builds ni aceptación runtime.

`scripts/verify-lss-reproducibility.py --source <HEAD> --output <directorio-privado>`
realiza dos builds limpios con buildx y Syft cuando existen, compara OCI/SBOM y
produce evidencia. En este host devuelve BLOCKED: faltan Docker/Syft. Para el
manifiesto verificado se exigen `--reproducibility-evidence` y seis `--sbom`; sin
ellos el manifiesto queda explícitamente limitado a referencias/checksums.

## Manifiesto

Invocar `package_artifacts.py --help`. Se requiere una entrada por componente:

```text
--component crm-api=<40-hex-source-sha>=<non-latest-tag>=<repo>@sha256:<64-hex>
```

y versiones explícitas de build, migración, Compose, workflow y fixture. Los
`--input` deben ser archivos no secretos. El manifiesto acredita referencias y
checksums, no que el digest remoto/local haya sido inspeccionado ni que QA haya
pasado. Esa reconciliación es una puerta independiente.

## Bloqueos operativos y límites actuales

El runtime integrado ya está desplegado y las pruebas ejecutadas se registran en
la evidencia enlazada. Cualquier nueva versión, migración, cambio de firewall,
monitorización, backup/restauración o carga pesada conserva sus gates y requiere
autorización para ese alcance. No usar providers reales ni activar acciones
externas durante pruebas ordinarias.

La matriz UI/Wave 1, los criterios funcionales abiertos y la aceptación de
producción siguen pendientes según los issues aplicables. No cerrar #240 ni
otros criterios únicamente por tener contenedores activos. La operación compartida,
concurrencia, fixtures, Mailpit, evidencia y limpieza siguen el runbook CT637.
