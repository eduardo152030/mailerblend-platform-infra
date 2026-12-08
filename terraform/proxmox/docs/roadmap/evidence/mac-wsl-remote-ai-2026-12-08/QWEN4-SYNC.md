# Sincronización MCA Qwen4 · evidencia de la ronda

Fecha: 8 de diciembre de 2026 (Europe/Madrid). Issue #312, PR #313, ronda `qwen4-sync`, SHA inicial `6f22c982ff637a3ceb4fb31b0c7d348087e021c7`. Estación: WSL2 `jainer@Jainer` y Windows 11.

## Baseline

Qwen4-35B-A3B UD-IQ4_XS, alias exacto `qwen4-35b-a3b-ud-iq4_xs`, endpoint existente `http://192.168.1.61:8080/v1`, Thinking OFF, reasoning budget 0, MTP OFF. Contexto servidor/cliente/salida/reserva: 65536/57344/4096/8192. Se conservan credencial privada 0600, streaming, tool calling, visión declarada, permisos, sesiones, identidades y rollback Ornith. La ventana del 8 al 15 de diciembre queda reservada a ingeniería real.

## Cambios

Se sincronizaron los clientes instalados MCA, `mac-ai`, OpenCode gestionado, VS Code Windows y Cline local. Las fuentes del instalador migran únicamente el alias Ornith activo anterior al nuevo default; no reescriben perfiles históricos. No se reinstalaron aplicaciones. La identidad MCA y el endpoint permanecen separados de Kimi_Moonshot AI y Codex.

## Resultados verificables

| Comprobación | Estado | Evidencia |
|---|---|---|
| Configuración instalada Qwen4 | PASS | Aserciones JSON/TOML con Python 3.12: alias, endpoint, contexto, Thinking OFF y permisos |
| Suite local | PASS | `python3 -m unittest discover -s tests/mac_ai -v`: 14 tests, OK |
| Sintaxis | PASS | `bash -n` y `py_compile`; `git diff --check` sin errores |
| VS Code configuración | PASS | Alias Qwen4, endpoint chat correcto, Thinking OFF, streaming/visión/tools y 65536/57344/4096 |
| VS Code GUI | NOT_TESTED | No se ejecutó una conversación gráfica; no se afirma lo contrario |
| Cline local | PASS | Alias Qwen4 y reasoning deshabilitado; demás proveedores preservados semánticamente |
| Aislamiento comercial | PASS | Kimi conserva `managed:kimi-code` y `kimi-code/kimi-for-coding`; hashes de Kimi/Codex OK; hogares separados |
| Rollback Ornith | PASS | Backups, `config/ornith-adq4.json`, archivos y evidencias históricas conservados |
| Mac sin cambios | PASS | Ningún SSH, túnel, reinicio, cambio de modelo/runtime/parámetros ni operación Mac ejecutada |
| Health/modelos/autenticación | BLOCKED | WSL y Windows conectan TCP 8080 pero reciben cero bytes HTTP hasta timeout; `/v1/models` también expira |
| Inferencia CLI/agentes/herramientas | BLOCKED | No se puede ejecutar sin API; no se afirma éxito ni se consumen reintentos largos |

`mac-ai status` a `2026-12-08T11:57:07Z` informó `Inferencia: NO DISPONIBLE · timed out`, error de modelos por timeout y OpenCode 1.19.6 presente; salida 1 a los 20 segundos. Un retry `/health` de 60 segundos también expiró sin bytes. El fallo es externo a la configuración cliente modificada y no autoriza administrar el Mac.

## Uso cuando la API vuelva

```bash
mac-ai status
mac-ai chat "Return exactly: MCA_QWEN4_OK"
mac-coding-agent --prompt "Return exactly: MCA_QWEN4_OK"
mac-ai agent
```

En VS Code seleccionar el agente **Mac Coding Agent** y el modelo local registrado. La validación gráfica queda pendiente. Las escrituras/comandos de OpenCode requieren aprobación interactiva. La credencial sigue en `~/.config/mac-coding-agent/api-key`, modo 0600, sin imprimir.

Informe operativo completo y obligación Telegram: `/home/jainer/work/mac-coding-agent-lab/QWEN4-OPERATIONAL-SYNC-2026-12-08.md`.
