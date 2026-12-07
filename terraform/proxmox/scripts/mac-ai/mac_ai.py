#!/usr/bin/env python3
"""mac-ai: local WSL chat and coding agent backed by the approved Mac API."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

VERSION = "1.0.0"
BASE_URL = "http://192.168.1.61:8080/v1"
MODEL = "ornith-1-5-35b-a3b-ad-q4_k-iq4_xs"
HOME = Path.home()
CONFIG_FILE = HOME / ".config" / "mac-ai" / "config.json"
OPENCODE_CONFIG = HOME / ".config" / "mac-ai" / "opencode.jsonc"
DEFAULT_KEY_FILE = HOME / ".config" / "mac-coding-agent" / "api-key"
DEFAULT_OPENCODE = HOME / ".local" / "lib" / "mac-ai" / "runtime" / "node_modules" / ".bin" / "opencode"
MAX_CONTEXT_TOKENS = 56000
MAX_OUTPUT_TOKENS = 4096


class MacAIError(RuntimeError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def load_config() -> dict:
    config = {
        "base_url": BASE_URL,
        "model": MODEL,
        "key_file": str(DEFAULT_KEY_FILE),
        "opencode_bin": str(DEFAULT_OPENCODE),
        "opencode_config": str(OPENCODE_CONFIG),
    }
    if CONFIG_FILE.exists():
        try:
            saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise MacAIError(f"No puedo leer {CONFIG_FILE}: {exc}") from exc
        for key in config:
            if key in saved and isinstance(saved[key], str):
                config[key] = saved[key]
    overrides = {
        "base_url": "MAC_AI_BASE_URL",
        "model": "MAC_AI_MODEL",
        "key_file": "MAC_AI_KEY_FILE",
        "opencode_bin": "MAC_AI_OPENCODE",
        "opencode_config": "MAC_AI_OPENCODE_CONFIG",
    }
    for key, variable in overrides.items():
        if os.environ.get(variable):
            config[key] = os.environ[variable]
    config["base_url"] = config["base_url"].rstrip("/")
    return config


def credential(config: dict) -> str:
    path = Path(config["key_file"]).expanduser()
    try:
        info = path.stat()
    except FileNotFoundError as exc:
        raise MacAIError(
            f"No existe la credencial autorizada en {path}. "
            "Ejecuta el instalador para configurarla una sola vez."
        ) from exc
    if not stat.S_ISREG(info.st_mode):
        raise MacAIError(f"La credencial {path} no es un archivo regular.")
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise MacAIError(f"Permisos inseguros en {path}; deben ser 0600 y pertenecer al usuario actual.")
    value = path.read_text(encoding="utf-8").strip()
    if not value:
        raise MacAIError(f"La credencial {path} está vacía.")
    return value


def request(
    config: dict,
    endpoint: str,
    payload: dict | None = None,
    timeout: int = 120,
    authenticated: bool = False,
):
    url = config["base_url"] + endpoint
    data = None
    headers = {"Accept": "application/json"}
    if authenticated or payload is not None:
        headers["Authorization"] = "Bearer " + credential(config)
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(url, data=data, headers=headers)
    try:
        return urlopen(req, timeout=timeout)
    except HTTPError as exc:
        body = exc.read(4096).decode("utf-8", errors="replace")
        try:
            detail = json.loads(body).get("error", body)
            if isinstance(detail, dict):
                detail = detail.get("message", str(detail))
        except (json.JSONDecodeError, AttributeError):
            detail = body
        messages = {
            401: "Credencial rechazada por el servidor",
            403: "Acceso denegado por el servidor",
            429: "El único slot de inferencia está ocupado",
            503: "El servidor está ocupado o el modelo no está disponible",
        }
        message = messages.get(exc.code, "Error HTTP del servidor")
        raise MacAIError(f"{message} (HTTP {exc.code}): {str(detail)[:500]}", exc.code) from exc
    except URLError as exc:
        raise MacAIError(
            f"No puedo conectar con el Mac en {config['base_url']}: {exc.reason}. "
            "Comprueba que el Mac esté encendido, conectado a la LAN y que llama-server siga activo."
        ) from exc
    except TimeoutError as exc:
        raise MacAIError("Tiempo de espera agotado al contactar con el Mac.") from exc


def health(config: dict) -> tuple[bool, str]:
    root = config["base_url"].removesuffix("/v1")
    req = Request(root + "/health", headers={"Accept": "application/json"})
    try:
        with urlopen(req, timeout=5) as response:
            body = response.read(1024).decode("utf-8", errors="replace").strip()
            return response.status == 200, f"HTTP {response.status} {body}"
    except (HTTPError, URLError, TimeoutError) as exc:
        return False, str(exc)


def models(config: dict) -> list[str]:
    with request(config, "/models", timeout=15, authenticated=True) as response:
        payload = json.load(response)
    return [item["id"] for item in payload.get("data", []) if isinstance(item.get("id"), str)]


def estimate_tokens(messages: list[dict]) -> int:
    return sum(max(1, len(str(message.get("content", ""))) // 4 + 4) for message in messages)


def trim_history(messages: list[dict]) -> list[dict]:
    if len(messages) == 1 and messages[0]["role"] == "system":
        return messages
    if estimate_tokens(messages[-1:]) > MAX_CONTEXT_TOKENS:
        raise MacAIError("El prompt supera el límite local de contexto; divídelo en partes más pequeñas.")
    result = list(messages)
    while estimate_tokens(result) > MAX_CONTEXT_TOKENS and len(result) > 2:
        del result[1:3]
    return result


def stream_chat(config: dict, messages: list[dict]) -> str:
    payload = {
        "model": config["model"],
        "messages": trim_history(messages),
        "stream": True,
        "max_tokens": MAX_OUTPUT_TOKENS,
    }
    attempts = 3
    for attempt in range(attempts):
        try:
            response = request(config, "/chat/completions", payload=payload, timeout=600)
            break
        except MacAIError as exc:
            retryable = exc.status in (429, 502, 503) or exc.status is None
            if not retryable or attempt == attempts - 1:
                raise
            delay = 2 ** attempt
            print(f"\n[Inferencia ocupada o no disponible; reintento {attempt + 2}/{attempts} en {delay}s]", file=sys.stderr)
            time.sleep(delay)
    chunks: list[str] = []
    try:
        with response:
            for raw in response:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line or line.startswith(":") or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    event = json.loads(data)
                    choice = event.get("choices", [{}])[0]
                    delta = choice.get("delta", {})
                    text = delta.get("content") or ""
                    if event.get("error"):
                        raise MacAIError(str(event["error"])[:500])
                except json.JSONDecodeError:
                    continue
                if text:
                    chunks.append(text)
                    print(text, end="", flush=True)
        if not chunks:
            raise MacAIError("El modelo devolvió una respuesta vacía.")
        return "".join(chunks)
    finally:
        print()


def read_prompt(args) -> str | None:
    if getattr(args, "file", None):
        if args.prompt:
            raise MacAIError("Usa un prompt o --file, no ambos.")
        try:
            text = Path(args.file).read_text(encoding="utf-8")
        except OSError as exc:
            raise MacAIError(f"No puedo leer el archivo {args.file}: {exc}") from exc
    elif args.prompt:
        text = " ".join(args.prompt)
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        return None
    if not text.strip():
        raise MacAIError("El prompt está vacío.")
    return text


def multiline() -> str:
    print("Modo multilínea: escribe /end en una línea nueva para terminar.")
    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line == "/end":
            break
        lines.append(line)
    return "\n".join(lines)


def chat_once(config: dict, prompt: str) -> int:
    messages = [
        {"role": "system", "content": "Eres un asistente útil, preciso y claro. Responde en el idioma del usuario."},
        {"role": "user", "content": prompt},
    ]
    try:
        stream_chat(config, messages)
        return 0
    except KeyboardInterrupt:
        print("\n[Respuesta cancelada]", file=sys.stderr)
        return 130


def chat_interactive(config: dict) -> int:
    messages = [
        {"role": "system", "content": "Eres un asistente útil, preciso y claro. Responde en el idioma del usuario."}
    ]
    print("Mac AI · chat interactivo. /help ayuda · /multi multilínea · /reset reinicia · /exit sale.")
    while True:
        try:
            prompt = input("Tú> ")
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print("\n[Sesión cerrada]")
            return 130
        command = prompt.strip().lower()
        if command in ("/exit", "/quit", "/salir"):
            return 0
        if command == "/help":
            print("/multi inicia un prompt multilínea; /end lo termina; /reset borra el contexto; /exit sale.")
            continue
        if command == "/reset":
            del messages[1:]
            print("[Contexto reiniciado]")
            continue
        if command == "/multi":
            prompt = multiline()
        if not prompt.strip():
            continue
        messages.append({"role": "user", "content": prompt})
        try:
            print("Mac> ", end="", flush=True)
            answer = stream_chat(config, messages)
            messages.append({"role": "assistant", "content": answer})
            messages[:] = trim_history(messages)
        except KeyboardInterrupt:
            print("\n[Respuesta cancelada; el contexto anterior se conserva]")
            messages.pop()
        except MacAIError as exc:
            print(f"\nError: {exc}", file=sys.stderr)
            messages.pop()


def command_chat(args) -> int:
    config = load_config()
    prompt = read_prompt(args)
    return chat_interactive(config) if prompt is None else chat_once(config, prompt)


def opencode_environment(config: dict) -> dict[str, str]:
    env = os.environ.copy()
    managed = Path(config["opencode_config"]).expanduser()
    env.update({
        "OPENCODE_CONFIG": str(managed),
        "OPENCODE_CONFIG_CONTENT": managed.read_text(encoding="utf-8"),
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
        "OPENCODE_DISABLE_MODELS_FETCH": "1",
        "OPENCODE_DISABLE_LSP_DOWNLOAD": "1",
        "OPENCODE_DISABLE_EXTERNAL_SKILLS": "1",
    })
    for name in list(env):
        if name.startswith(("OPENAI_", "ANTHROPIC_", "KIMI_", "MOONSHOT_")):
            env.pop(name, None)
    return env


def command_agent(args) -> int:
    config = load_config()
    binary = Path(config["opencode_bin"]).expanduser()
    managed_config = Path(config["opencode_config"]).expanduser()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise MacAIError(f"OpenCode no está instalado en {binary}; ejecuta el instalador de mac-ai.")
    if not managed_config.is_file():
        raise MacAIError(f"Falta la configuración gestionada {managed_config}; ejecuta el instalador.")
    ok, detail = health(config)
    if not ok:
        raise MacAIError(f"El Mac no está disponible: {detail}")
    available = models(config)
    if config["model"] not in available:
        raise MacAIError(f"El modelo {config['model']} no aparece en /v1/models: {', '.join(available)}")
    prompt = read_prompt(args)
    model_ref = "mac/" + config["model"]
    base = [str(binary), "--pure", "--model", model_ref]
    cwd = os.getcwd()
    if prompt is None:
        command = base + ["--mini", "."]
        if args.session:
            command = base + ["--mini", "--session", args.session, "."]
        elif args.continue_session:
            command = base + ["--mini", "--continue", "."]
    else:
        command = base + ["run", "--dir", cwd]
        if args.session:
            command += ["--session", args.session]
        elif args.continue_session:
            command += ["--continue"]
        command.append(prompt)
    try:
        return subprocess.call(command, cwd=cwd, env=opencode_environment(config))
    except KeyboardInterrupt:
        print("\n[Agente cancelado]", file=sys.stderr)
        return 130


def command_models() -> int:
    config = load_config()
    for model in models(config):
        suffix = " (predeterminado)" if model == config["model"] else ""
        print(model + suffix)
    return 0


def command_status() -> int:
    config = load_config()
    print(f"mac-ai {VERSION}")
    print(f"Directorio actual: {os.getcwd()}")
    print(f"Endpoint: {config['base_url']} (HTTP LAN sin cifrar; no exponer públicamente)")
    ok, detail = health(config)
    print(f"Inferencia: {'OK' if ok else 'NO DISPONIBLE'} · {detail}")
    try:
        found = models(config)
        print("Autenticación: OK")
        print("Modelos: " + (", ".join(found) if found else "ninguno"))
    except MacAIError as exc:
        print(f"Autenticación/modelos: ERROR · {exc}")
    binary = Path(config["opencode_bin"]).expanduser()
    if binary.exists():
        result = subprocess.run([str(binary), "--version"], text=True, capture_output=True, timeout=15)
        print(f"Agente: OpenCode {result.stdout.strip() if result.returncode == 0 else 'ERROR'}")
    else:
        print("Agente: NO INSTALADO")
    print("Gestión diaria: conexión HTTP directa y autenticación automática; no hay túneles ni procesos gestionados.")
    return 0 if ok else 1


def command_doctor() -> int:
    config = load_config()
    failures = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" · {detail}" if detail else ""))
        if not ok:
            failures += 1

    check("Python", sys.version_info >= (3, 10), sys.version.split()[0])
    key = Path(config["key_file"]).expanduser()
    try:
        info = key.stat()
        secure = info.st_uid == os.getuid() and not (stat.S_IMODE(info.st_mode) & 0o077)
        check("Credencial", secure, f"{key} · modo {stat.S_IMODE(info.st_mode):04o}")
    except FileNotFoundError:
        check("Credencial", False, str(key))
    ok, detail = health(config)
    check("Health del Mac", ok, detail)
    try:
        found = models(config)
        check("Autenticación y modelo", config["model"] in found, ", ".join(found))
    except MacAIError as exc:
        check("Autenticación y modelo", False, str(exc))
    binary = Path(config["opencode_bin"]).expanduser()
    check("OpenCode ejecutable", binary.is_file() and os.access(binary, os.X_OK), str(binary))
    check("Configuración OpenCode", Path(config["opencode_config"]).expanduser().is_file())
    executable = Path(os.path.abspath(sys.argv[0]))
    path_entries = [Path(item) for item in os.environ.get("PATH", "").split(os.pathsep)]
    check("Acceso global", executable.parent in path_entries, str(executable))
    check("Sin túneles", True, "arquitectura HTTP directa")
    print("Límite: los permisos del agente son controles de aplicación, no un sandbox del sistema operativo.")
    return 1 if failures else 0


def command_test() -> int:
    config = load_config()
    ok, detail = health(config)
    if not ok:
        raise MacAIError(detail)
    found = models(config)
    if config["model"] not in found:
        raise MacAIError("El modelo aprobado no está disponible.")
    print("PASS health, autenticación y descubrimiento de modelo")
    prompt = "Responde exactamente MAC_AI_OK. No uses herramientas ni añadas explicación."
    print("Respuesta real de Ornith:")
    result = chat_once(config, prompt)
    if result == 0:
        print("PASS inferencia real")
    return result


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="mac-ai",
        description="Chat y coding agent locales en WSL usando Ornith en el Mac.",
        epilog=(
            "Ejemplos:\n"
            "  mac-ai chat\n"
            "  mac-ai chat \"Explica Kubernetes\"\n"
            "  mac-ai chat --file prompt.md\n"
            "  cat prompt.md | mac-ai chat\n"
            "  mac-ai agent\n"
            "  mac-ai agent \"Revisa este repositorio\"\n"
            "  mac-ai agent --file task.md\n"
            "  mac-ai status && mac-ai doctor"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    result.add_argument("--version", action="version", version=f"mac-ai {VERSION}")
    commands = result.add_subparsers(dest="command")
    for name in ("chat", "agent"):
        sub = commands.add_parser(name, help="conversación" if name == "chat" else "coding agent en el directorio actual")
        sub.add_argument("--file", "-f", help="lee el prompt desde un archivo")
        sub.add_argument("prompt", nargs="*", help="prompt directo; conserva saltos de línea dentro de comillas")
        if name == "agent":
            sub.add_argument("--continue", dest="continue_session", action="store_true", help="continúa la sesión nativa del directorio")
            sub.add_argument("--session", help="reanuda un identificador de sesión nativa de OpenCode")
    for name in ("status", "doctor", "test", "models"):
        commands.add_parser(name, help=name)
    commands.add_parser("help", help="muestra esta ayuda")
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command in (None, "help"):
        parser().print_help()
        return 0
    try:
        if args.command == "chat":
            return command_chat(args)
        if args.command == "agent":
            return command_agent(args)
        if args.command == "models":
            return command_models()
        if args.command == "status":
            return command_status()
        if args.command == "doctor":
            return command_doctor()
        if args.command == "test":
            return command_test()
        raise MacAIError(f"Comando no soportado: {args.command}")
    except MacAIError as exc:
        print(f"mac-ai: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
