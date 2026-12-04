# LSS — distribución OCI privada

Estado: IN PROGRESS; QA activado, implementación actual requiere revisión independiente.

## Evidencia ejecutada 03/12/2026

- Método: artefacto Actions privado run `47222031450`, OCI round-1 exacto, retención 30 días. Sin registry/rebuild CT637. Manifest generado desde OCI existente PASS.
- Platform manifest/Docker ID observado: CRM API `f419ad020bace5b3ec6d7ccb14dd97f903b95647870fcce61841c322b7c43c67`; UI `3b39d9a20d1956d40d05dd1fc9d2d755bc99c692dce214179dd5044dbbe93f99`; worker `8366c9884a3d957036d909cb2b96659fab082122223887601e9ebf41ef04f6f2`; mock/E2E `1e96759e3341e909e61b4a8082687f2ad17e08d65be851f17daf3a511b8124fb`.
- Cinco imágenes cargadas con config bytes y compressed/uncompressed layers verificados; seis referencias upstream inmutables. Stable 11 preservados.
- Correcciones runtime reales: health CRM UI 8080, n8n cache privado 128MiB UID/GID1000, router UI8080, monitor loopback18099.
- `lss-integrated-qa` healthy; E2E PASS 0 fallos/0 acciones externas. `lss-migration-rehearsal`: 28/29 repetición, reconciliación histórica y rollback guard PASS. Stable `sistenovo_qa` intacta.
- Runtime isolation PASS: DNAT, DOCKER-USER, INPUT/FORWARD, IPv4/IPv6, cross-project/provider denial, rollback/reapply, SSH/monitoring. Worker live auth/malformed/mock PASS. Stable synthetic regression posterior 6/6 PASS.
- Límite: esto no completa CRM-01…13, WRK-01…07 ni SIS-01…10 ni acepta producción. No cerrar #195/#196/#200/#201/#203/#230/#235/#240 sin esa evidencia. La ejecución actual y sus bloqueos se registran en `WAVE1-QA-ACCEPTANCE.md` y PR #286.

- Rama/worktree: `feat/lss-oci-distribution`, `/home/jainer/work/mailerblend-platform-infra-lss-oci-distribution`.
- Base/inicio `implementation`: `5062b1c4c7a359dcdb554d966b9f4db96aba5f6f` (#261/#262/#263 integrados).
- Epic #173; Gates D/E. Sin GHCR ni nuevo registry: artefactos Actions privados, retención 30 días.

El workflow conserva el verifier y empaqueta `*-1.oci.tar` sin rebuild ni conversión de identidad. Docker import se ejecuta en CT637; el image ID real se observa sin equipararlo al config digest. Se exporta temporalmente la imagen importada para probar config bytes y DiffIDs contra OCI. Manifest separa platform manifest digest, config digest, OCI index JSON hash, archive SHA, plataforma y source; load receipt registra Docker image ID real.

CT637 valida checksums/config/layers, capacidad y 11 stable containers antes de `docker image load`; no compila, prune, borra imágenes/volúmenes ni modifica stable. El antiguo `stage-runtime-images.sh` se elimina. Solo tras cinco identidades PASS se crean env privados y se activa aislamiento/workloads.
