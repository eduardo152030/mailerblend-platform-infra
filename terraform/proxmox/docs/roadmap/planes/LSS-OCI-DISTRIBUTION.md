# LSS — distribución OCI privada

Estado: IN PROGRESS; implementación actual requiere revisión independiente.

- Rama/worktree: `feat/lss-oci-distribution`, `/home/jainer/work/mailerblend-platform-infra-lss-oci-distribution`.
- Base/inicio `implementation`: `5062b1c4c7a359dcdb554d966b9f4db96aba5f6f` (#261/#262/#263 integrados).
- Epic #173; Gates D/E. Sin GHCR ni nuevo registry: artefactos Actions privados, retención 30 días.

El workflow conserva el verifier y empaqueta `*-1.oci.tar` sin rebuild ni conversión de identidad. Docker import se ejecuta en CT637; el image ID real se observa sin equipararlo al config digest. Se exporta temporalmente la imagen importada para probar config bytes y DiffIDs contra OCI. Manifest separa platform manifest digest, config digest, OCI index JSON hash, archive SHA, plataforma y source; load receipt registra Docker image ID real.

CT637 valida checksums/config/layers, capacidad y 11 stable containers antes de `docker image load`; no compila, prune, borra imágenes/volúmenes ni modifica stable. El antiguo `stage-runtime-images.sh` se elimina. Solo tras cinco identidades PASS se crean env privados y se activa aislamiento/workloads.
