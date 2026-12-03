# CT633–635 — Medición y optimización de rendimiento

Seguir primero el [plan](../../docs/roadmap/planes/CT633-635-KNOWLEDGE-PERFORMANCE-PLAN.md)
y la [guía operativa](KNOWLEDGE-PLATFORM.md). Este procedimiento no autoriza un
apply, una recarga ni cambios de recursos. Todo se ejecuta desde archivos
versionados y mediante SSH estricto; no usar `pct shell`, `docker exec` ni
ediciones manuales.

## Baseline sin escrituras documentales

Definir fuera del historial las rutas privadas autorizadas `LOGIN_JSON` y
`OUTLINE_TOKEN_FILE`. La URL del documento de prueba se usa solo para lectura.

```bash
python3 scripts/knowledge-platform/performance-baseline.py \
  --iterations 3 --login-json "$LOGIN_JSON" \
  --token "$OUTLINE_TOKEN_FILE" --document-url "$DOC_URL" \
  --output docs/roadmap/evidence/2026-12-03-knowledge-performance-baseline.json
```

El script cierra el navegador, no guarda cookies, elimina query strings de la
evidencia y registra HTTP/API, navegador, recursos, LCP y long tasks. `wall_ms`
no incluye `settle_ms`, que queda como campo separado. No utilizar esta medida
como prueba de aceptación humana ni como benchmark de concurrencia.

## Pruebas locales

```bash
python3 -m unittest discover -s tests/knowledge-platform -v
bash -n services/common/knowledge-health/probe.sh \
  services/common/knowledge-health/install.sh \
  scripts/knowledge-platform/apply-nginx-performance.sh \
  scripts/knowledge-platform/deploy-performance.sh
```

La suite ejecuta la sonda en un directorio temporal, comprueba la escritura
atómica y la métrica de duración, limita gzip a CT634, revisa logs sin query
strings, percentiles, backups, SSH estricto e idempotencia. La imagen Nginx no
está disponible localmente; `nginx -t` es una guarda obligatoria en la receta,
antes de cualquier HUP productivo.

## Aplicación acotada — requiere autorización explícita

Revisar primero plan, diff y estado productivo. Aplicar CT634 de forma
independiente y comprobar antes de continuar:

```bash
scripts/knowledge-platform/deploy-performance.sh gateway infra-diagrams
```

El orquestador copia por SSH a PVE, usa `pct push`, conserva el archivo anterior,
valida Nginx, recarga mediante HUP y ejecuta rollback automático ante fallo.
Si el candidato no cambia, no valida ni recarga. Después, con autorización para
instrumentación:

```bash
scripts/knowledge-platform/deploy-performance.sh probe infra-diagrams
scripts/knowledge-platform/deploy-performance.sh probe infra-knowledge
scripts/knowledge-platform/deploy-performance.sh probe infra-modeling
scripts/knowledge-platform/deploy-performance.sh gateway infra-knowledge
```

La receta de sondas conserva las versiones anteriores y no activa alertas. El
gateway CT633 solo añade tiempos al formato de log existente; no abre un log
nuevo ni registra query strings. CT635 no recibe cambios Nginx ni de recursos.

## Verificación posterior

1. Repetir la baseline a un archivo `...-after.json` y comparar p50/p95, LCP,
   long tasks, bytes y errores con la misma ruta y número de iteraciones.
2. Confirmar que `app.min.js` devuelve `Content-Encoding: gzip` cuando el
   cliente lo admite y que el cuerpo comprimido es aproximadamente <=3,2 MiB.
3. Comprobar Draw.io con guardado, segunda edición, recarga y reapertura según
   [el procedimiento nativo](KNOWLEDGE-PLATFORM.md#editor-drawio-en-ct634).
4. Verificar Outline `/home`, API y el documento; verificar las tres métricas
   `knowledge_app_probe_success`, `..._duration_seconds` y `..._timestamp_seconds`.
5. Comprobar salud Docker/Nginx, TLS y SSH estrictos. Repetir cada receta: debe
   informar `Sin cambios Nginx` o no cambiar archivos ni recargar servicios.
6. Registrar evidencia y cualquier regresión. No aumentar CPU/RAM sin la
   correlación exigida por el plan.

## Incidencia de bind mount y recreación autorizada

En el primer piloto, `install` reemplazó el inode del archivo montado como archivo
único. Los HUP recargaron el inode antiguo y no activaron gzip pese a que el
archivo del host y `nginx -t` eran correctos. El rollback dejó la configuración
original y el gateway sano, sin recrearlo.

La receta ahora conserva inodes al copiar, verifica gzip directamente desde
CT109 y ejecuta rollback si el encoding o tamaño no son los esperados. Si el
montaje ya quedó desprendido, **no reintentar `apply`**: se requiere una
autorización explícita para recrear únicamente `infra-diagrams-gateway-1`:

```bash
scripts/knowledge-platform/deploy-performance.sh recreate infra-diagrams
```

`recreate` fuerza solo ese contenedor, conserva backup, valida antes, comprueba
salud y vuelve a exigir gzip real. No se ejecuta durante la preparación.

### Resultado del piloto — 03/12/2026

La recreación autorizada terminó PASS: gzip externo 2 876 714 bytes (−74,1%),
segunda aplicación `Sin cambios Nginx`, Draw.io wall −38,7% y LCP −17,3% en una
muestra de tres iteraciones, no un test de carga. Movimiento sintético con
`files.create` 200 y ambas figuras editables tras recarga. Evidencia:
`docs/roadmap/evidence/2026-12-03-knowledge-gzip-result.json`.

La edición nativa eliminó `PlantUML SHA256` del bloque gestionado. Se restauró
el bloque canónico conservando el exterior; la publicación final fue
`unchanged`, revisión 18, con PNG y fuente válidos. Después de cualquier edición
nativa, comprobar siempre el bloque PlantUML antes de declarar coexistencia.

## Rollback

Ante regresión o fallo de salud, detener el lote y ejecutar solo el objetivo:

```bash
scripts/knowledge-platform/deploy-performance.sh rollback infra-diagrams
scripts/knowledge-platform/deploy-performance.sh rollback infra-knowledge
scripts/knowledge-platform/deploy-performance.sh rollback-probe infra-diagrams
scripts/knowledge-platform/deploy-performance.sh rollback-probe infra-knowledge
scripts/knowledge-platform/deploy-performance.sh rollback-probe infra-modeling
```

Conservar backups y evidencias. Después del rollback repetir salud y baseline.
Los cambios de recursos, si se justifican en otra ronda, revierten exclusivamente
mediante inventario y Terraform dirigido, nunca mediante `pct set`.
