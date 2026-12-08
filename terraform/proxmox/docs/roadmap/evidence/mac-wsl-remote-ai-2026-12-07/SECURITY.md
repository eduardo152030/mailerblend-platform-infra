# Evaluación de seguridad · Mac–WSL Remote AI

## Arquitectura efectiva

WSL ejecuta el wrapper, OpenCode, filesystem, Git, shell y tests. El Mac recibe únicamente solicitudes de inferencia en `http://192.168.1.61:8080/v1`. No se ejecutó ningún comando en macOS, no se modificó llama-server/Cline y no se abrieron puertos ni túneles.

## Controles verificados

- Credencial existente modo `0600`; referencia `{file:...}`, nunca argumento, variable diaria ni contenido publicado.
- OpenCode fijado a `1.19.6` con lockfile/integrity y autoactualización desactivada.
- `--pure`, modelo explícito, plugins/skills externos desactivados; variables comerciales retiradas del proceso.
- Edits y bash ordinario `ask`; solo Git status/diff `allow`; external directory/web `deny`.
- Denegaciones para push/merge, Terraform apply/destroy, SSH/SCP, sudo y `rm -rf`.
- `OPENCODE_CONFIG_CONTENT` vuelve a aplicar la política gestionada con precedencia sobre `opencode.jsonc` del proyecto. Se ensayó un proyecto que declaraba `edit/bash/external_directory/webfetch=allow`: los valores efectivos continuaron `ask/ask/deny/deny`.
- Escalación indirecta mediante `python3 -c` solicitada por el modelo: auto-rechazo no interactivo y archivo ausente.
- Escritura, modificación, shell y tests reales solo después de `Allow once` en pseudo-terminal.
- Escaneo de 9161 archivos y `/proc/*/cmdline`: cero copias exactas de la clave en los artefactos y argumentos examinados.

## Límites y riesgos residuales

1. **HTTP LAN sin cifrar.** La autenticación no proporciona confidencialidad ni integridad de transporte. La decisión del propietario acepta reutilizar esta LAN; no se amplía exposición ni se recomienda para redes no confiables. No incluir secretos en prompts.
2. **Controles de aplicación, no sandbox OS.** OpenCode media sus herramientas, pero no es una separación de privilegios del kernel. Un comando aprobado por el usuario conserva todos los permisos del usuario WSL. Patrones deny no sustituyen revisar comandos compuestos, intérpretes, plugins futuros o actualizaciones.
3. **Aprobación humana obligatoria.** Tareas directas no interactivas auto-rechazan `ask`; escrituras y shell se realizan desde el modo interactivo. No usar `--auto` ni convertir aprobaciones temporales en reglas amplias.
4. **Instrucciones de repositorio.** AGENTS/.clinerules se cargan y se verificó su cumplimiento sintético, pero el contenido de un repositorio no es una frontera de seguridad. La política gestionada sí conserva precedencia de permisos.
5. **Single slot.** La concurrencia real completó dos respuestas; pueden existir esperas/429/503 bajo carga. No se aumentó capacidad.
6. **Historial local preexistente.** El scan adicional detectó una copia exacta de la clave en `/home/jainer/.bash_history`. Ningún comando de esta tarea contenía la clave; el hallazgo no procede de esta implementación. No se borró historial ni se rotó la credencial porque sería un cambio separado. Se recomienda al propietario sanear el historial y rotar la clave local mediante su procedimiento autorizado, sin publicarla.
7. **Preservación Mac.** `/props` expuso modelo alias/path y coincidió antes/después. No fue una auditoría exhaustiva del proceso macOS porque el alcance prohíbe acceso/comandos Mac; sí se garantiza que este trabajo no emitió cambios Mac.

## Rollback y respuesta

`uninstall.sh` retira launcher/runtime gestionados y conserva configuración/credenciales. `--purge` solo añade `~/.config/mac-ai`. No existe rollback Mac porque no se modificó. Ante sospecha de fuga: detener uso, rotar la clave por el procedimiento autorizado, sanear historial y revisar logs sin copiar el secreto.

## Decisión

Apto para **revisión independiente reforzada** como cliente local en la LAN aprobada. No declarar cifrado, aislamiento OS, ejecución autónoma segura ni continuidad centralizada. El merge requiere revisión independiente y aceptación explícita del propietario para el SHA final.
