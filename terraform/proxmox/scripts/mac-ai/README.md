# mac-ai · fuentes de instalación

`mac_ai.py` implementa chat, diagnóstico y lanzamiento del agente. `opencode.jsonc` fija el proveedor Ornith y permisos restrictivos; la clave se sustituye por una referencia a archivo privado durante la instalación.

- Instalación: `bash install.sh`
- Reinstalación idempotente: repetir el mismo comando.
- Desinstalar conservando configuración: `bash uninstall.sh`
- Purgar solo la configuración gestionada: `bash uninstall.sh --purge`
- Bootstrap reproducible: `bash bootstrap.sh <SHA-completo-del-commit>`.

No contiene secretos. OpenCode está fijado en `package-lock.json`; el chat usa solo la biblioteca estándar de Python.
