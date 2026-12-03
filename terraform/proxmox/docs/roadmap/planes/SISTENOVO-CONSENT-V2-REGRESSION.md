# Sistenovo consent-v2 regression — Issue #246

Estado: IN PROGRESS. Implementación autorizada; revisión independiente y merge pendientes.

## Trazabilidad

- Issue: #246; Epic raíz: #173.
- PR: https://github.com/eduardo152030/mailerblend-platform-infra/pull/253.
- Rama: `fix/sistenovo-consent-v2-regression`.
- Worktree: `/home/jainer/work/mailerblend-platform-infra-consent-v2-246`.
- Base e inicio de ronda `implementation`: `d9d5cf739b007c989cd090fc159ad36002756830`.
- Sesión de implementación/remediación: sesión Cline actual. No constituye revisión independiente.

## Alcance

Corregir la fixture L4 para que ejercite `sistenovo-consent-v2`, conservar una aserción explícita de rechazo de v1 y mantener las negativas de fixture y permisos granulares de Google/Microsoft. Ejecutar la regresión de atribución y la suite CRM completa con PostgreSQL 16 desechable cuando el harness local lo permita. Preparar evidencia para ejecutar la misma matriz en main, PR #244 y un candidato temporal #244+#246.

No se modifica comportamiento de aplicación, migraciones, producción, PR #244 ni infraestructura CT637. El candidato temporal no se publica ni se fusiona.

## Contrato verificado

`authority.snapshot_purposes` exige `sistenovo-consent-v2`, `updated_at`, timestamps válidos, permisos `granted` solo para Google/Microsoft y `unknown` para el resto, `ad_personalization=denied`, y rechaza identificadores fixture. El plan L4 documenta v1 para evidencia QA histórica, pero v2 para el snapshot productivo. La ejecución inicial de la corrección demostró una segunda divergencia de la fixture: concedía `ad_personalization`. Se corrigen ambas; no se justifica relajar la aplicación.

## Criterios y pruebas

- Los casos Google/Microsoft válidos usan v2 y pasan sin eliminar assertions.
- El mismo caso con v1 se rechaza; fixture y permiso granular denegado siguen rechazados.
- `test_l4_release_profiles.py` y `test_attribution_v1.py` pasan.
- La suite completa registra passed/failed/skipped y códigos de salida exactos en main, #244 y #244+#246.
- Los 16 casos PostgreSQL se ejecutan con socket `/tmp`, PostgreSQL 16, datos sintéticos y `PHASE3_PG_BIN` para restore; ningún skip obligatorio se presenta como pase.
- `git diff --check`, diff diferencial, PR abierto y handoff independiente con SHA/base exactos.

## Resultados de implementación — 03/12/2026

Entorno: Python 3.12.14, pytest 9.2.0, PostgreSQL 16.16 extraído en `/tmp`, TCP desactivado (`listen_addresses=''`), socket privado `/tmp/lss-consent-pg16-socket`, base sintética `phase3`. Se aplicaron el esquema base, migraciones 01–27 necesarias y el equivalente schema-only de 25 para la nomenclatura QA en `phase3`; la migración versionada no fue modificada. PR #244 usó también su migración 28 y su harness `LSS_TEST_PG_BIN` con clústeres desechables propios.

| Árbol exacto | Resultado completo | Skips | Clasificación |
|---|---:|---:|---|
| main `d9d5cf739b007c989cd090fc159ad36002756830` | 45 passed, 2 failed | 0 | Dos fallos preexistentes de fixture L4 |
| #244 `c69b5af1941aa1a3b58c7b548e3c0e06690e6b91` | 58 passed, 2 failed | 0 | Mismos fallos preexistentes; ninguno nuevo |
| #246, árbol de implementación | 47 passed | 0 | Los 16 casos PostgreSQL ejecutados, incluido restore |
| Temporal #244 + corrección #246 | **60 passed** | **0** | Integración verde; árbol temporal no publicado ni fusionado |

Comandos: `PYTHONPATH=app PGUSER=postgres PHASE3_PG_SOCKET=/tmp/lss-consent-pg16-socket PHASE3_PG_PORT=55432 PHASE3_PG_BIN=<pg16> LSS_TEST_PG_BIN=<pg16> python -m pytest -q -rs -o asyncio_default_fixture_loop_scope=function tests`. Logs sanitizados: `/tmp/lss-main-d9d5-full-pg16.log`, `/tmp/lss-244-c69b5af-all-pg16.log`, `/tmp/lss-246-full-pg16-r3.log`, `/tmp/lss-244-c69b5af-plus-246-all-pg16.log`.

## Siguiente paso

Una sesión separada debe revisar el diff y repetir o contrastar la evidencia contra el SHA final del PR. Esta sesión no declara revisión independiente. El propietario decide aprobación e integración; no hay despliegue ni merge.
