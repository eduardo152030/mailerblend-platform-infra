#!/usr/bin/env python3
"""Actualiza únicamente el mapa SASL upstream. Lee Email y Pass por stdin."""

import argparse
import fcntl
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile


PRIVATE = Path("/etc/infra-mail/private")
SOURCE = PRIVATE / "relay-password"
LIVE = Path("/etc/postfix/relay-password")
DATABASE = LIVE.with_suffix(".db")
FILES = (SOURCE, LIVE, DATABASE)


class RotationError(Exception):
    """Error de validación con mensaje apto para el operador."""


def command(*args):
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            check=True, text=True)
    return result.stdout.strip()


def map_value():
    fields = {}
    for line in sys.stdin:
        match = re.fullmatch(r"[ \t]*(Email|Pass)[ \t]*[:=][ \t]*(\S(?:.*\S)?)\s*",
                             line, re.IGNORECASE)
        if not match or match[1].lower() in fields:
            raise RotationError("Formato de credenciales inválido")
        fields[match[1].lower()] = match[2]
    user = fields.get("email", "")
    password = fields.get("pass", "")
    if (not re.fullmatch(r"[^\s:@]+@[^\s:@]+", user) or not password
            or not f"{user}{password}".isprintable()):
        raise RotationError("Cuenta o contraseña inválida")
    return f"{user}:{password}"


def install(source, destination):
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stage:
        temporary = Path(stage.name)
        try:
            with source.open("rb") as stream:
                shutil.copyfileobj(stream, stage)
            stage.flush()
            os.fsync(stage.fileno())
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)


def validate_and_reload():
    command("postfix", "check")
    command("postfix", "reload")


def restore(backup):
    for index, destination in enumerate(FILES):
        install(backup / str(index), destination)
    validate_and_reload()


def backup_current():
    backup = Path(tempfile.mkdtemp(prefix="rotation-", dir=PRIVATE))
    for index, source in enumerate(FILES):
        shutil.copyfile(source, backup / str(index))
    print(f"Copia privada para reversión: {backup.name}", flush=True)
    return backup


def rotate():
    value = map_value()
    target = (PRIVATE / "relay-host").read_text().strip()
    if (not re.fullmatch(r"\[[a-zA-Z0-9.-]+\]:(465|587)", target)
            or command("postconf", "-h", "relayhost") != target
            or command("postconf", "-h", "smtp_sasl_password_maps") != f"hash:{LIVE}"
            or command("postconf", "-h", "smtp_sasl_auth_enable") != "yes"):
        raise RotationError("El transporte activo no coincide con los mapas previstos")

    contents = f"{target} {value}\n"
    command("postfix", "check")
    if (SOURCE.read_text() == contents and LIVE.read_text() == contents
            and command("postmap", "-q", target, f"hash:{LIVE}") == value):
        print("Mapa vigente y compilado. Sin recarga.")
        return

    with tempfile.TemporaryDirectory(prefix="upstream-", dir=PRIVATE) as directory:
        candidate = Path(directory) / LIVE.name
        candidate.write_text(contents)
        command("postmap", f"hash:{candidate}")
        if command("postmap", "-q", target, f"hash:{candidate}") != value:
            raise RotationError("El mapa compilado no coincide con el candidato")
        activate((candidate, candidate, candidate.with_suffix(".db")))


def activate(sources):
    backup = backup_current()
    try:
        for source, destination in zip(sources, FILES, strict=True):
            install(source, destination)
        validate_and_reload()
    except (OSError, subprocess.SubprocessError, KeyboardInterrupt):
        try:
            restore(backup)
        except (OSError, subprocess.SubprocessError, KeyboardInterrupt):
            raise RotationError(f"Reversión fallida. Revisar la copia privada {backup.name}.") from None
        print("Configuración anterior restaurada y recargada.", file=sys.stderr)
        raise
    print("Mapas privados instalados. Postfix validado y recargado.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rollback", metavar="ROTATION")
    args = parser.parse_args()
    os.umask(0o077)
    if os.geteuid() != 0:
        raise RotationError("Se requiere root en CT632")
    if PRIVATE.is_symlink() or PRIVATE.stat().st_uid != 0 or PRIVATE.stat().st_mode & 0o077:
        raise RotationError("Directorio de credenciales sin protección")
    for path in FILES:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise RotationError("Mapa ausente o sin protección")
    lock_path = PRIVATE / "upstream-rotation.lock"
    with os.fdopen(os.open(lock_path, os.O_CREAT | os.O_NOFOLLOW | os.O_WRONLY, 0o600),
                   "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.rollback is None:
            rotate()
            return
        if not re.fullmatch(r"rotation-[a-zA-Z0-9_]+", args.rollback):
            raise RotationError("Identificador de reversión inválido")
        backup = PRIVATE / args.rollback
        if backup.is_symlink() or not backup.is_dir() or backup.stat().st_mode & 0o077:
            raise RotationError("Copia de reversión inválida")
        activate(tuple(backup / str(index) for index in range(len(FILES))))


if __name__ == "__main__":
    try:
        main()
    except RotationError as error:
        print(error, file=sys.stderr)
        sys.exit(1)
    except (UnicodeError, ValueError) as error:
        print("Rotación rechazada:", type(error).__name__, file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError as error:
        print(f"Error en {error.cmd[0]} (estado {error.returncode}).", file=sys.stderr)
        sys.exit(1)
    except (OSError, KeyboardInterrupt) as error:
        print("Rotación interrumpida:", type(error).__name__, file=sys.stderr)
        sys.exit(1)
