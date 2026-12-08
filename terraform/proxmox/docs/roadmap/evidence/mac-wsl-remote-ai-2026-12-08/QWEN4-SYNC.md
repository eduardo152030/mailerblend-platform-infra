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
| Health/modelos/autenticación | PASS | El PO ejecutó `mac-ai status`: HTTP 200, autenticación OK, Qwen4 activo y OpenCode 1.19.6 |
| `mac-ai chat` | PASS | El PO obtuvo exactamente `MCA_QWEN4_OK`; generación Python operativa, con error algorítmico menor ajeno a infraestructura |
| MCA CLI | PASS | `mac-coding-agent --prompt`: `MCA_QWEN4_OK`, salida 0; sesión `session_67d6e113-95ac-4878-b1ae-5fc66ddd83bc` |
| `mac-ai agent` solo lectura | PASS | Tool `Read input.txt` visible y sentinel `MCA_INPUT_SENTINEL_7419`, salida 0 |
| Tools MCA reales | PASS | Traza: Read ×3, Write ×1, Bash ×1 y cinco resultados; archivos verificados por bytes |
| Thinking OFF / identidad live | PASS | Traza Qwen4 exacta, solo partes `text`, sin partes reasoning/thinking |

El bloqueo HTTP inicial quedó superado y se conserva como antecedente. En la reanudación se ejecutaron secuencialmente MCA CLI, OpenCode read-only y una tarea aislada en `/tmp/mca-qwen4-live-acceptance`. Esta leyó `input.txt`, creó `created-by-agent-qwen4.txt` (`MCA_QWEN4_FILE_OK`), ejecutó `printf` para crear `command-evidence-qwen4.txt` (`MCA_QWEN4_COMMAND_OK`) y releyó ambos. La verificación local independiente comprobó contenido exacto; la sesión `session_d9ce337f-1841-4b56-ac74-27493b8ed4cc` acredita herramientas reales, no afirmaciones del modelo. Los hashes de Kimi comercial y Codex permanecen OK.

## Uso operativo

```bash
mac-ai status
mac-ai chat "Return exactly: MCA_QWEN4_OK"
mac-coding-agent --prompt "Return exactly: MCA_QWEN4_OK"
mac-ai agent
```

En VS Code seleccionar el agente **Mac Coding Agent** y el modelo local registrado. La validación gráfica queda pendiente. Las escrituras/comandos de OpenCode requieren aprobación interactiva. La credencial sigue en `~/.config/mac-coding-agent/api-key`, modo 0600, sin imprimir.

Informe operativo completo y obligación Telegram: `/home/jainer/work/mac-coding-agent-lab/QWEN4-OPERATIONAL-SYNC-2026-12-08.md`.
