#!/usr/bin/env bash
set -euo pipefail
umask 077

PREFIX=${MAC_AI_INSTALL_ROOT:-"$HOME/.local/lib/mac-ai"}
BIN_DIR=${MAC_AI_BIN_DIR:-"$HOME/.local/bin"}
LAUNCHER="$BIN_DIR/mac-ai"
PURGE=0
if [ "${1:-}" = "--purge" ]; then
  PURGE=1
elif [ "$#" -ne 0 ]; then
  printf 'Uso: uninstall.sh [--purge]\n' >&2
  exit 2
fi

if [ -L "$LAUNCHER" ] && [ "$(readlink "$LAUNCHER")" = "$PREFIX/mac_ai.py" ]; then
  rm -f "$LAUNCHER"
fi
rm -f "$PREFIX/mac_ai.py"
if [ -d "$PREFIX/runtime" ]; then
  rm -rf -- "$PREFIX/runtime"
fi
rmdir "$PREFIX" 2>/dev/null || true

if [ "$PURGE" = 1 ]; then
  CONFIG_DIR=${MAC_AI_CONFIG_DIR:-"$HOME/.config/mac-ai"}
  case "$CONFIG_DIR" in
    "$HOME"/.config/mac-ai|/tmp/*)
      rm -rf -- "$CONFIG_DIR"
      ;;
    *)
      printf 'No se purga una ruta de configuración no reconocida: %s\n' "$CONFIG_DIR" >&2
      exit 1
      ;;
  esac
fi

for RC in "$HOME/.bashrc" "$HOME/.zshrc"; do
  [ -f "$RC" ] || continue
  RC_FILE="$RC" python3 - <<'PY'
import os
from pathlib import Path
path = Path(os.environ['RC_FILE'])
lines = path.read_text().splitlines(keepends=True)
output = []
skip = False
for line in lines:
    if line.strip() == '# mac-ai managed PATH':
        skip = True
        continue
    if skip:
        if line.startswith('case ":$PATH:"') and '.local/bin' in line:
            skip = False
        continue
    output.append(line)
if output != lines:
    path.write_text(''.join(output))
PY
done

printf 'mac-ai desinstalado. Configuración y credenciales conservadas.\n'
if [ "$PURGE" = 1 ]; then
  printf 'Se eliminó únicamente la configuración privada de mac-ai.\n'
fi
