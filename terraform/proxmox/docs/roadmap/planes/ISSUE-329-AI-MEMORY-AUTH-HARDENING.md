# ISSUE-329 — Endurecimiento de autenticación y permisos en AI-Memory (CT640)

- **Estado:** READY_FOR_INDEPENDENT_REVIEW (sin despliegue en CT640)
- **Issue:** [#329](https://github.com/eduardo152030/mailerblend-platform-infra/issues/329) (Parent epic #309)
- **Rama:** `ops/issue-329-agent-memory-auth-hardening`
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-issue-329`
- **SHA base:** `5aae2211cce69c3464e8d26c42fff01df7d30ad6`
- **Fecha:** 2026-12-13 (Europe/Madrid)

## Alcance y cambios

- **`setup-secrets.sh`:**
  - `config.toml` (que contiene `token_pepper`) se crea y actualiza de forma atómica con permisos **`0600`** (antes `0644`). El servicio systemd corre como `root`, por lo que el endurecimiento no afecta al arranque.
  - Generación atómica de `auth_token` en archivo temporal `0400` con `trap` de limpieza: un fallo de `docker run` o un token vacío aborta sin dejar un archivo `auth_token` vacío que bloquee reintentos.
  - Rechazo de `token_pepper` o `auth_token` existentes pero vacíos.
- **`setup-auth.sh`:**
  - Eliminada la tubería `api-key add | head | tr > key_file` que enmascaraba fallos de emisión. Ahora se captura la salida, se valida que la clave no esté vacía y se escribe atómicamente con `0600`.
  - Si la clave existe en el servidor pero falta el archivo local (o está vacío), el script **aborta con exit 4 (fail-closed)** en lugar de omitir la emisión o rotar silenciosamente la credencial.
- **`deploy.sh`:**
  - El bootstrap de `config.toml` desde `config.toml.example` usa ahora permisos **`0600`** (antes `0644`). Si `config.toml` ya existe, se re-aplica `chmod 600` para corregir permisos demasiado abiertos heredados.
- **`setup-secrets.sh`:**
  - `umask 077` al inicio del script: los archivos temporales que contienen secretos (`token_pepper`, `auth_token`) nacen directamente con `0600`, sin pasar por permisos más abiertos.
  - Generación atómica de `token_pepper` en archivo temporal `0400` (antes se escribía directamente en el destino).
- **`setup-auth.sh`:**
  - `umask 077` al inicio del script: los archivos temporales `.agent-*.key.XXXXXX` nacen con `0600` desde la creación.
- **Pruebas:** `tests/agent_memory/test_setup_auth_hardening.py` (7 casos con mocks de `docker` y `jq`).

## Hallazgo de arquitectura pendiente (upstream v3.7.4)

El comportamiento de auto-creación de proyectos inexistentes al escribir con un token de agente ordinario (detectado en `tradeintuit/journal`, PR #373) depende del binario upstream `ai-memory` v3.7.4. Estos scripts endurecen el aprovisionamiento local, pero la denegación server-side por defecto requiere una versión upstream que la soporte o un proxy de autorización; **no** se declara resuelta por este PR.

### Aislamiento server-side de proyectos — PENDIENTE EXPLÍCITO

El aislamiento entre proyectos en el servidor AI-Memory (denegación por defecto cuando un token de agente intenta escribir en un proyecto para el que no tiene grant explícito) **sigue siendo una dependencia upstream no resuelta**. Los scripts de este PR (`setup-auth.sh`) crean los proyectos con `--mode restricted` y otorgan grants explícitos, pero la garantía efectiva de que un token ordinario **no puede** escribir en proyectos ajenos recae íntegramente en el binario `ai-memory` v3.7.4, que hoy auto-crea proyectos inexistentes sin verificar permisos. Hasta que upstream implemente la denegación server-side o se despliegue un proxy de autorización, este control es **parcial y no verificable desde los scripts locales**. No se declara resuelto ni aceptado.

## Validación y límites

- `sh -n services/infra-agent-memory/setup-auth.sh services/infra-agent-memory/setup-secrets.sh services/infra-agent-memory/deploy.sh` → OK.
- `python3 -m unittest discover -s tests/agent_memory -p 'test_setup_auth_hardening.py' -v` → 7/7 OK.
- Sin despliegue en CT640 ni rotación de credenciales reales. La aplicación en producción requiere autorización específica del propietario y revisión independiente.
