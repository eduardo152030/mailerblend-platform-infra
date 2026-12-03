# CT633–635 — Rendimiento de la plataforma de conocimiento

03/12/2026 Europe/Madrid. Ronda `implementation`, base
`bcdef9085df0fe7abdce503210be0448d9e59df0`, rama
`ops/knowledge-platform-performance`, worktree
`../mailerblend-platform-infra-knowledge-performance`.
Plan propuesto por el agente y aprobado por el propietario para preparación,
medición e implementación local. **STOP: cualquier apply, recarga o cambio
productivo requiere una autorización explícita adicional.**

## Diagnóstico previo (solo lectura)

- CT633: 2 CPU/3072 MiB, 2367 MiB disponibles, Outline ~208 MiB, disco 14%,
  sin OOM ni throttling. HTML frío mediano 52 ms, `documents.info` 42 ms,
  `collections.list` 27 ms, carga Chromium `/login` ~0,52 s. Assets Brotli,
  immutable y HTTP/2. No se acredita falta de recursos ni lentitud backend.
- CT634: 1 CPU/1536 MiB, 1211 MiB disponibles, Draw.io ~79 MiB de 1 GiB,
  loopback 1,1 ms, carga Chromium ~0,42 s. `app.min.js` transfiere 11 116 483
  bytes sin Content-Encoding ni Cache-Control; ETag/Last-Modified presentes.
  Gzip nivel 3 local: 2 876 714 bytes, reducción estimada 74,1%.
- CT635: 1 CPU/2048 MiB, PlantUML ~224 MiB de 1 GiB, sin OOM ni throttling.
  Render SVG real mediano 26 ms; primera home 2,99 s, siguientes ~11 ms.
- PVE: 21 GiB disponibles, CPU mayormente ociosa y cgroups sin presión I/O
  relevante. Las lecturas PSI dentro de LXC no se atribuyeron a cada CT; se
  usaron los cgroups del host para las conclusiones.

Limitación: la queja de lentitud de CT633 no se reproduce en rutas públicas y
REST. No se cambiarán recursos sin una traza autenticada que localice el
componente lento. CT634 sí presenta exceso objetivo de transferencia estática.

## Alcance

1. Crear baseline reproducible para navegador/API/recursos, sin modificar
   documentos ni credenciales y sin exposición de secretos.
2. Añadir duración a las sondas versionadas y tiempos upstream a los access
   logs Nginx existentes, sin query strings ni activación de logs nuevos.
3. Preparar gzip para JavaScript/CSS/JSON/SVG en CT634, nivel conservador 3,
   manteniendo TLS, ACL, ETag/Last-Modified y sin caché permanente para assets
   no versionados.
4. Validar localmente y dejar preparada una aplicación acotada e idempotente.

Excluido en esta ronda: aumentos de CPU/RAM/disco, cambios de versión,
firewall/ACL, permisos Outline, documentos, despliegues, recargas y apertura de
logs nuevos. CT635 no recibe cambios de recursos/JVM sin evidencia contraria.

## Criterios de aceptación y pruebas

- Baseline autenticado y público con TTFB, DOM/load, recursos, bytes, API y
  percentiles acotados; ningún contenido Outline modificado.
- Sondas emiten `knowledge_app_probe_duration_seconds` y conservan las métricas
  y escritura atómica actuales; pruebas unitarias PASS.
- Nginx contiene tiempos request/upstream sin `$args`/`$query_string`.
- Gzip solo CT634; sintaxis y contenido validados; transferencia objetivo
  <=3,2 MiB cuando el cliente acepta gzip, comprobable tras despliegue.
- Draw.io conserva guardado, segunda edición, recarga y reapertura tras el
  despliegue autorizado; PlantUML y Outline permanecen funcionales.
- Segunda aplicación sin cambios ni recargas innecesarias.
- `git diff --check`, JSON, enlaces y suites acotadas PASS; evidencia y diff
  diferencial sin secretos. PR abierto para revisión antes de producción.

## Puertas condicionadas para una ronda posterior

- CPU CT633 2→4 solo si presión/uso sostenido se correlaciona con latencia.
- RAM CT633 3072→4096 solo con presión, swapping u OOM correlacionados.
- PostgreSQL/Redis/CT109/JVM solo si la traza los identifica como origen.
- Toda modificación LXC se hará por inventario y Terraform `-target` con
  `-parallelism=1`, plan revisado, autorización y rollback a valores previos.

## Resultado de preparación — READY FOR REVIEW

Baseline autenticada ejecutada sin escrituras documentales: siete comprobaciones
HTTP/API y nueve de navegador. Medianas: `/home` 306 ms, documento 873 ms,
LCP del documento 964 ms y long tasks 218 ms; `documents.info` p50 70 ms y
`collections.list` p50 22 ms. No aparece un cuello de botella CPU/RAM/backend
que justifique escalar CT633. La muestra es pequeña y no es test de carga ni
aceptación humana; las nuevas métricas permiten vigilancia posterior.

Preparados: baseline reproducible y evidencia
`docs/roadmap/evidence/2026-12-03-knowledge-performance-baseline.json`, sondas
con duración, logs request/upstream sin query strings, gzip CT634, recetas con
backup/HUP/rollback y orquestador SSH estricto. La estimación local del bundle
queda registrada en el JSON. Runbook:
`docs/runbooks/KNOWLEDGE-PLATFORM-PERFORMANCE.md`.

Ocho pruebas unitarias PASS, incluida ejecución real de sonda en temporal;
`bash -n` y sintaxis Python PASS. No hay Nginx/Docker local, por lo que
`nginx -t` queda como guarda obligatoria antes de HUP y no se declara ejecutado.
**No se aplicaron cambios en producción, recargas, Terraform ni recursos.**

Siguiente: revisión del PR y decisión explícita sobre aplicar primero CT634;
después medir el mismo baseline y solo entonces autorizar instrumentación
restante. Cualquier regresión exige rollback y detiene el lote.

[PR #169](https://github.com/eduardo152030/mailerblend-platform-infra/pull/169).


## Ronda review-01 — autorización piloto gzip CT634

03/12/2026 Europe/Madrid. Base `3e5447ae48f24e86207eb31a9c06158aa2a246b6`;
misma rama, worktree y PR #169. El propietario autoriza **solo gzip en CT634**
y su verificación posterior. El cambio de `drawio_access` con tiempos queda
fuera del piloto y se retira del candidato para no aplicar instrumentación
adicional. Se conservan TLS, ACL, ETag/Last-Modified y el log anterior.

Criterios: `nginx -t` antes de HUP, backup y rollback automático, salud Draw.io,
Content-Encoding gzip y cuerpo comprimido <=3,2 MiB, baseline posterior,
reapertura editable, segunda receta `Sin cambios Nginx`. Probes, CT633, CT635,
Terraform y cambios de recursos permanecen fuera de ejecución.

### Resultado review-01 — ROLLED BACK / BLOCKED

Dos aplicaciones pasaron `nginx -t`, HUP y salud, pero no activaron gzip. La
causa es el bind mount de archivo único: el primer `install` reemplazó el inode
y los workers conservaron el antiguo; copiar después no reconcilia ese montaje.
Se ejecutó rollback: `CONFIG_ORIGINAL_OK`, gateway `Up 12 days`, sin recreación,
`app.min.js` 11 116 483 bytes y sin Content-Encoding. La home usa gzip global
de CT109 y no se confundió con el objetivo del piloto.

La receta quedó corregida para preservar inodes y verificar gzip desde CT109
con rollback automático. Nueve pruebas y `bash -n` PASS. Queda preparado, pero
**no ejecutado**, el modo `recreate` exclusivo de `infra-diagrams-gateway-1`.
Siguiente gate: autorización expresa de esa recreación y verificación posterior.


## Ronda review-02 — recreación gateway autorizada

03/12/2026 Europe/Madrid. Base `5ebb699a62c5da1b4b1e33630a951098057470a9`;
misma rama, worktree y PR #169. El propietario autoriza **únicamente recrear
`infra-diagrams-gateway-1`**. Quedan excluidos Draw.io, bases de datos, Redis,
CT633, CT635, probes, Terraform y recursos.

Ejecutar `deploy-performance.sh recreate infra-diagrams`, que fuerza solo ese
contenedor, valida antes, conserva backup, comprueba salud y exige gzip directo
CT109→CT634 con rollback automático. Después verificar encoding/tamaño,
baseline, edición nativa y `apply` idempotente `Sin cambios Nginx`.

### Resultado review-02 — DONE técnico CT634

Recreación exclusiva de `infra-diagrams-gateway-1`: `nginx -t`, salud y gzip
CT109 PASS (2 876 631 bytes). Cliente externo: `Content-Encoding: gzip`,
`Vary: Accept-Encoding`, 2 876 714 bytes (−74,1%), ETag/Last-Modified intactos.
Segunda aplicación: `Sin cambios Nginx` y gzip nuevamente verificado. Draw.io y
cAdvisor permanecen `Up 12 days`; solo el gateway fue recreado.

Baseline antes/después (3 muestras, no test de carga): Draw.io wall 273,75→167,94
ms (−38,7%), LCP 508→420 ms (−17,3%), long tasks 432→383 ms (−11,3%). Outline
home −2,2% y documento +1,4%, variación pequeña sin decisión de escalado.
Funcionalidad nativa: movimiento sintético, `files.create` 200 y rectángulo más
elipse editables tras recarga. PlantUML terminó `unchanged`, revisión 18, PNG y
fuente válidos. La edición nativa eliminó la línea `PlantUML SHA256`; se
restauró el bloque canónico conservando el exterior y el diagrama antes de la
verificación final. Evidencia: `docs/roadmap/evidence/2026-12-03-knowledge-gzip-result.json`.

No se activaron probes, logs CT633, recursos ni Terraform. Instrumentación
restante requiere autorización separada.
