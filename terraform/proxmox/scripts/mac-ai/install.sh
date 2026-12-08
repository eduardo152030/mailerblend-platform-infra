#!/usr/bin/env bash
set -euo pipefail
umask 077

SOURCE=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPOSITORY=$(CDPATH= cd -- "$SOURCE/../../../.." && pwd)
PREFIX=${MAC_AI_INSTALL_ROOT:-"$HOME/.local/lib/mac-ai"}
BIN_DIR=${MAC_AI_BIN_DIR:-"$HOME/.local/bin"}
CONFIG_DIR=${MAC_AI_CONFIG_DIR:-"$HOME/.config/mac-ai"}
OPENCODE_VERSION=1.19.6
KEY_SOURCE="$HOME/.config/mac-coding-agent/api-key"

for command in python3 npm; do
  if ! command -v "$command" >/dev/null 2>&1; then
    printf 'ERROR: falta la dependencia %s.\n' "$command" >&2
    exit 1
  fi
done
python3 -c 'import sys; assert sys.version_info >= (3, 10), "Se requiere Python 3.10+"'

install -d -m 700 "$PREFIX" "$PREFIX/runtime" "$CONFIG_DIR"
install -d -m 755 "$BIN_DIR"

if [ ! -f "$KEY_SOURCE" ] || [ "$(stat -c '%a' "$KEY_SOURCE")" != 600 ] || [ "$(stat -c '%u' "$KEY_SOURCE")" != "$(id -u)" ]; then
  if [ -f "$CONFIG_DIR/api-key" ] && [ "$(stat -c '%a' "$CONFIG_DIR/api-key")" = 600 ] && [ "$(stat -c '%u' "$CONFIG_DIR/api-key")" = "$(id -u)" ]; then
    KEY_SOURCE="$CONFIG_DIR/api-key"
  else
    CLINE_PROVIDERS="$HOME/.cline/data/settings/providers.json"
    RECOVERED=0
    if [ -f "$CLINE_PROVIDERS" ]; then
      if CLINE_PROVIDERS="$CLINE_PROVIDERS" KEY_TARGET="$CONFIG_DIR/api-key" python3 - <<'PY'
import json, os
from pathlib import Path
source = Path(os.environ['CLINE_PROVIDERS'])
target = Path(os.environ['KEY_TARGET'])
data = json.loads(source.read_text())
settings = data.get('providers', {}).get('openai-compatible', {}).get('settings', {})
key = settings.get('apiKey', '')
if settings.get('baseUrl', '').rstrip('/') != 'http://192.168.1.61:8080/v1' or not isinstance(key, str) or not key.strip():
    raise SystemExit(1)
target.write_text(key.strip() + '\n')
os.chmod(target, 0o600)
PY
      then
        KEY_SOURCE="$CONFIG_DIR/api-key"
        RECOVERED=1
      fi
    fi
    if [ "$RECOVERED" = 0 ]; then
      if [ ! -t 0 ]; then
        printf 'ERROR: no hay credencial local autorizada. Ejecuta el instalador interactivamente.\n' >&2
        exit 1
      fi
      printf 'Introduce una vez la clave local de inferencia (no se mostrará): '
      IFS= read -rs API_KEY
      printf '\n'
      if [ -z "$API_KEY" ]; then
        printf 'ERROR: clave vacía.\n' >&2
        exit 1
      fi
      KEY_SOURCE="$CONFIG_DIR/api-key"
      printf '%s\n' "$API_KEY" > "$KEY_SOURCE"
      chmod 600 "$KEY_SOURCE"
      unset API_KEY
    fi
  fi
fi

CONFIG_FILE="$CONFIG_DIR/config.json" KEY_SOURCE="$KEY_SOURCE" OPENCODE_BIN="$PREFIX/runtime/node_modules/.bin/opencode" OPENCODE_CONFIG="$CONFIG_DIR/opencode.jsonc" python3 - <<'PY'
import json, os
from pathlib import Path
path = Path(os.environ['CONFIG_FILE'])
try:
    config = json.loads(path.read_text()) if path.exists() else {}
except json.JSONDecodeError:
    config = {}
model = config.get('model')
if model in (None, 'ornith-1-5-35b-a3b-ad-q4_k-iq4_xs'):
    model = 'qwen4-35b-a3b-ud-iq4_xs'
config.update({
    'base_url': config.get('base_url', 'http://192.168.1.61:8080/v1'),
    'model': model,
    'key_file': os.environ['KEY_SOURCE'],
    'opencode_bin': os.environ['OPENCODE_BIN'],
    'opencode_config': os.environ['OPENCODE_CONFIG'],
})
path.write_text(json.dumps(config, indent=2) + '\n')
os.chmod(path, 0o600)
PY

install -m 700 "$SOURCE/mac_ai.py" "$PREFIX/mac_ai.py"
LAUNCHER="$BIN_DIR/mac-ai"
if { [ -e "$LAUNCHER" ] || [ -L "$LAUNCHER" ]; } && [ "$(readlink "$LAUNCHER" 2>/dev/null || true)" != "$PREFIX/mac_ai.py" ]; then
  cp -p "$LAUNCHER" "$LAUNCHER.pre-mac-ai-$(date +%Y%m%d%H%M%S)"
fi
ln -sfn "$PREFIX/mac_ai.py" "$LAUNCHER"

OPENCODE="$PREFIX/runtime/node_modules/.bin/opencode"
INSTALLED_VERSION=''
if [ -x "$OPENCODE" ]; then
  INSTALLED_VERSION=$("$OPENCODE" --version 2>/dev/null || true)
fi
if [ "$INSTALLED_VERSION" != "$OPENCODE_VERSION" ]; then
  install -m 600 "$SOURCE/package.json" "$SOURCE/package-lock.json" "$PREFIX/runtime/"
  npm ci --prefix "$PREFIX/runtime" --no-audit --no-fund
fi

TEMPLATE="$SOURCE/opencode.jsonc" TARGET="$CONFIG_DIR/opencode.jsonc" KEY_SOURCE="$KEY_SOURCE" python3 - <<'PY'
import json, os
from pathlib import Path
config = json.loads(Path(os.environ['TEMPLATE']).read_text())
config['provider']['mac']['options']['apiKey'] = '{file:' + os.environ['KEY_SOURCE'] + '}'
target = Path(os.environ['TARGET'])
target.write_text(json.dumps(config, indent=2) + '\n')
os.chmod(target, 0o600)
PY

GUIDE="$REPOSITORY/como hablar con mac.md"
if [ ! -f "$GUIDE" ]; then
  printf 'ERROR: falta la guía %s.\n' "$GUIDE" >&2
  exit 1
fi
install -m 600 "$GUIDE" "$HOME/como hablar con mac.md"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *)
    SHELL_NAME=$(basename "${SHELL:-/bin/bash}")
    case "$SHELL_NAME" in
      zsh) RC="$HOME/.zshrc" ;;
      *) RC="$HOME/.bashrc" ;;
    esac
    if [ ! -f "$RC" ] || ! grep -qF '# mac-ai managed PATH' "$RC"; then
      [ ! -f "$RC" ] || cp -p "$RC" "$RC.mac-ai-backup-$(date +%Y%m%d%H%M%S)"
      {
        printf '\n# mac-ai managed PATH\n'
        printf 'case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) export PATH="$HOME/.local/bin:$PATH" ;; esac\n'
      } >> "$RC"
    fi
    ;;
esac

printf 'mac-ai instalado: %s\n' "$BIN_DIR/mac-ai"
printf 'OpenCode: %s\n' "$OPENCODE_VERSION"
printf 'Guía: %s\n' "$HOME/como hablar con mac.md"
printf 'Credencial: reutilizada sin mostrar ni copiar su valor al registro.\n'
