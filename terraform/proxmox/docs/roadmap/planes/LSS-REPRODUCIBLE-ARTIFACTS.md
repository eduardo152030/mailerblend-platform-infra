# LSS reproducible artifacts — #192

Estado: IN PROGRESS; preparación dependiente, sin despliegue ni cierre automático.

## Trazabilidad

- Issue: #192; Epic #175; root #173.
- Rama: `feat/lss-reproducible-artifacts`.
- Worktree: `/home/jainer/work/mailerblend-platform-infra-lss-artifacts-192`.
- Base nativa inicial: PR #252, `09e6cef170ed09e76d2e9a20b26b635f57a00f6b`.
- Base sincronizada/revalidada: PR #252 `4e9bb954a09e06228d3912147dab7d23e5f98b55`; la evidencia anterior queda histórica tras rebase.
- Ronda `implementation` inicio: `09e6cef170ed09e76d2e9a20b26b635f57a00f6b`.
- Sesión de implementación: Cline actual; requiere sesión independiente separada.

## Alcance

CRM API source-complete con lockfile hashes y base Python inmutable; validar CRM UI lock/bases existentes; Dockerfile/lockfile para Signals Worker sin instalación al arranque; referencias inmutables para n8n 2.8.3, PostgreSQL 16 y Redis; packaging local de mocks/E2E; manifest con fuente, inputs, checksums, digest, SBOM, migración, workflow y fixture; script de dos builds/verificación cuando exista un engine soportado.

#217 conserva la propiedad de exports sanitizados de workflows y #218 la orquestación humana. #245 conserva endpoint injection y seguridad del worker. No se importa automatización browser ni se cierra #192 sin todas sus dependencias y evidencia runtime.

## Criterios verificables

- Ningún Dockerfile/Compose soportado usa `latest`, base mutable o instalación de dependencias al arranque.
- CRM API/UI, worker, mock y E2E tienen contexto y lockfile de fuentes suficientes.
- El registro de artefactos incluye referencias digest y versiones de schema; SBOM requerida en build real.
- La herramienta rechaza manifiestos sin digest/SBOM y distingue `DEFINITION_READY` de `REPRODUCED`.
- Dos clean builds comparan OCI digest, SBOM y contenido cuando el entorno tenga Docker/Podman/buildah compatible. Sin engine se reporta BLOCKED, no PASS.
- Tests estáticos/unitarios, lock validation, diff check, PR e handoff independiente.

## Resultado local — 03/12/2026

- 6 tests nuevos +16 Wave 2 =22 tests PASS tras rebase; lockfiles CRM/worker con hashes y regeneración byte-idéntica.
- CRM lock SHA-256 `2d1afdee2571d41549d7ed47a395dcc6fa91fba386d11b44b4bc00c05de20844`; worker `9774559dc1179c56cbc12135d4f3d9aca31558d9ef817195bfeaf0bed65e3e2e`.
- Registry público: n8n `2.8.3` digest `sha256:53004142b0e93de1e9e31943e601ed9bd4b24ca82a307864ccadf1820b627e5e`, source `89e17ea540e980bdd3e5f75ab8d30241c9c317ee`; PostgreSQL `f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d`; Redis `c1e88455c85225310bbea54816e9c3f4b5295815e6dbf80c34d40afc6df28275`.
- `verify-lss-reproducibility.py`: **BLOCKED exit 2**, faltan Docker/Syft. Evidencia `/tmp/lss-192-blocked-evidence/evidence.json`. No se produjo OCI/SBOM real.
- Workflow CI añadido para contratos; checks de GitHub se reportan solo tras observarlos en el HEAD publicado.

## Ronda `review-01` — corrección CI

Inicio `5422fa810ceb668cc83e4bfc250ac33feae5a3e9`. Los tests de GitHub pasaron, pero el step whitespace falló porque el checkout no tenía `origin/feat/lss-wave2-ct637-qa`. Se habilita fetch-depth 0 y fetch explícito de `github.base_ref` a `FETCH_HEAD`. La evidencia del HEAD anterior queda histórica; revisar el nuevo HEAD y ambos eventos CI.

## Ronda `review-02` — stacked rebase y builds GitHub

- Base main tras #252: `9e587283b23dc1d658cf0988240abe87ac222ba4`; inicio `7c03fc0da316b89bc8e9f11c1997b97dcb9747c4`.
- Conflictos Compose resueltos conservando #245 (bind/auth/provider/health) y #254 (imagen/lock/no startup install).
- Revalidación local: 22 artifact/QA tests +11 worker tests+8 subtests PASS.
- Se añade job GitHub Ubuntu Docker/buildx con Syft verificado por checksum, dos clean builds OCI y SBOM de bases upstream. El resultado real se registrará desde CI; ningún PASS se asume antes de observarlo.

## Ronda `review-03` — checksum installer fix

Inicio `db68f066dcc1a99db531d31b84344f2807a7b994`. El primer job real no llegó a builds: el archivo local se llamaba `syft.tar.gz` y sha256sum buscaba correctamente el nombre oficial. Se conserva checksum y se usa el nombre oficial para descarga/check/extract. Revisar el nuevo run antes de cualquier PASS.

## Ronda `review-04` — module-relative build context

Inicio `3dcb79cd37a393d84920d5b9bd42f10015482f13`. El primer build real demostró que `git archive` ya produce rutas relativas al módulo. Se elimina el prefijo duplicado `terraform/proxmox` y se añade test. Evidencia CI anterior: run 47177000808, contexto inexistente; no fue fallo de dependencias ni red.

## Ronda `review-05` — unique clean directories

Inicio `f65b5fc6fee33fb9a4d825e471f6c7e02ad5f6c2`. Tras corregir el contexto, el segundo componente reutilizaba `source-1` ya existente. Cada componente/ronda usa ahora un directorio y tar único, con test de regresión. Run anterior 47177752716; no se afirma comparación completa.

## Ronda `review-06` — Dockerfile ARG syntax

Inicio `59773e9aad395ced34ce21b768f32abc7d331f9b`. CRM API/UI/worker completaron dos builds; mock falló porque Dockerfile no acepta `${VAR:?msg}` en FROM. Se usa `${PYTHON_IMAGE}` con validación digest obligatoria en RUN y test negativo. Run anterior 47179289981; aún no se afirma todo el conjunto.

## Ronda `review-07` — SBOM IDs and OCI content evidence

Inicio `bba71a374f5b160ec859c3a387e30a1fe20430ef`. Run 47180373752 ejecutó todos los builds/SBOM y detectó NON_DETERMINISTIC_CONTENT. La normalización remapea IDs aleatorios y quita solo nombre temporal del documento, preservando paquetes/layers/dependencias. Sobre los artifacts reales, UI/mock/E2E ya son iguales; API/worker siguen distintos. Se añaden hashes de config, created y layer digests para diagnosticar sin exportar entornos. Tests cubren que un cambio de layer sigue siendo detectado.

## Ronda `review-08` — deterministic Python bytecode

Inicio `379ae0698a33e154821789af73c5b4e4e46c5d3f`. Run 47182516946: UI/mock/E2E REPRODUCED con OCI/config/layers/SBOM iguales; API/worker comparten la capa pip y tienen layers diferentes con created igual. Se fuerza `compileall --invalidation-mode checked-hash` en ambos para evitar pyc dependientes de timestamps, sin excluir layers ni bajar el gate.

## Ronda `review-09` — compileall CLI

Inicio `cff3b2060c21f7fc4484ebbc8e71eaca6dedb002`. Run 47183782404 mostró que Python 3.12 compileall usa `-f`, no `--force`; el build terminó antes de comparar. Se corrige solo el flag, conservando checked-hash y el gate.

## Límite actual

Este host no tiene daemon Docker/Podman/buildah ni Syft. Se validaron resolución, empaquetado y rechazo fail-closed, pero no builds limpios ni digest/SBOM finales. La reconciliación CT618/619/620, integración #244/#245, #217/#218, revisión independiente y aceptación PO permanecen abiertos. PR parcial, no cierra #192.
