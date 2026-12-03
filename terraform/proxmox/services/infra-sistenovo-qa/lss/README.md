# LSS QA candidate definitions for CT637

Estos archivos son candidatos de preparación. No están instalados en CT637 ni
validados con Docker Engine. No forman parte del proyecto `sistenovo-crm-qa`.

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

CRM API/UI, n8n y Signals Worker deben construirse desde fuentes revisadas con
lockfiles y bases inmutables. El CRM Dockerfile actual aún usa `python:3.12-slim`
y actualiza pip; n8n producción usa `latest`; el worker instala al arrancar y no
tiene Dockerfile fuente en main. Estas deficiencias permanecen en #192 y no se
declaran resueltas por este manifiesto.

## Manifiesto

Invocar `package_artifacts.py --help`. Se requiere una entrada por componente:

```text
--component crm-api=<40-hex-source-sha>=<non-latest-tag>=<repo>@sha256:<64-hex>
```

y versiones explícitas de build, migración, Compose, workflow y fixture. Los
`--input` deben ser archivos no secretos. El manifiesto acredita referencias y
checksums, no que el digest remoto/local haya sido inspeccionado ni que QA haya
pasado. Esa reconciliación es una puerta independiente.

## Bloqueos operativos

La remediación candidate de #245 añade endpoint injection QA y este Compose usa
solo mocks/credencial sintética dedicada. Debe integrarse/revisarse por SHA antes
de ejecutar el worker; no levantar una prueba válida contra providers reales.
Firewall, Profile B, backups, engine Compose, workflows y regresión en CT637
requieren autorización y evidencia posteriores.
