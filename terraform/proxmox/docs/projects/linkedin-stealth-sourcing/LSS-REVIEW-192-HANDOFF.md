# Handoff de revisión independiente — #192 artifact definitions

Estado: READY FOR SEPARATE REVIEW OF DEFINITIONS; **#192 NO COMPLETADO**.

- Rama: `feat/lss-reproducible-artifacts`.
- Base inicial: PR #252 `09e6cef170ed09e76d2e9a20b26b635f57a00f6b`; base actual revalidada `4e9bb954a09e06228d3912147dab7d23e5f98b55`. Si vuelve a avanzar, esta evidencia queda invalidada.
- Implementación: sesión Cline del 03/12/2026; no es revisión independiente.
- HEAD final/base efectiva y diff: comprobar en el cuerpo del PR y API antes de revisar. Las rondas CI/stacked rebase posteriores invalidan HEADs anteriores. La ronda actual añade builds OCI/SBOM reales en GitHub Actions; revisar el job y artifacts, no solo los contratos.

## Qué revisar

- CRM API: base Python digest, `requirements.lock` con hashes, sin pip upgrade, revisión OCI obligatoria.
- CRM UI: dos bases digest y package-lock preexistente; no se afirma build.
- Signals Worker: Dockerfile y lock, imagen obligatoria, sin bind de fuente ni pip al arranque; Redis digest.
- Mock/E2E: revisión/base inmutable, compile en memoria sin pyc timestamps.
- n8n/PostgreSQL/Redis: `upstream-artifacts.json`, digest multiarquitectura y child amd64; n8n source tag commit.
- `verify-lss-reproducibility.py`: dos archivos limpios, no-cache, OCI digest exacto, Syft CycloneDX, normalización limitada a identidad/fecha del documento, `REPRODUCED` solo si todo coincide.
- `package_artifacts.py`: exige seis SBOM y evidencia, cruza estado/fuente/digest para modo verificado; definition-only sigue marcado como no reproducido.

## Evidencia local

- 6 tests nuevos +16 Wave 2 =22 tests PASS tras rebase; compile/YAML/diff checks PASS.
- Lock CRM regenerado byte-idéntico: SHA-256 `2d1afdee2571d41549d7ed47a395dcc6fa91fba386d11b44b4bc00c05de20844`.
- Lock worker regenerado byte-idéntico: SHA-256 `9774559dc1179c56cbc12135d4f3d9aca31558d9ef817195bfeaf0bed65e3e2e`.
- Build real: **BLOCKED**, faltan `docker` y `syft`; evidencia `/tmp/lss-192-blocked-evidence/evidence.json`, exit 2.
- No se ejecutaron builds OCI, generación real SBOM, providers reales, despliegue ni reconciliación runtime nueva.

## Pendiente para #192

Ejecutar dos builds en entorno aislado Docker/buildx+Syft, comparar contenido/SBOM, revisar metadata no determinista sin ocultar diferencias, mapear CT618/619/620, integrar #245 y #244, y obtener revisión/PO separadas. #217/#218 conservan workflows y orquestación. No cerrar #192 por este PR parcial.
