"""CT630: recupera pesos ausentes sin sobrescribir archivos del operador."""
import hashlib
from pathlib import Path
import subprocess
import tempfile

BASE = ('https://huggingface.co/unsloth/gemma-4-E4B-it-GGUF/resolve/'
        'bfc15c382204943c3a8fff0c750b94ae2364d7a3/')
MODEL = 'gemma-4-E4B-it-UD-Q4_K_XL.gguf'
FILES = [
    (MODEL, MODEL, '3cf61de12daa015ee0f7b68e7b7c541405bf220e1e942bad8b47cab827d7df80'),
    ('mmproj-F16.gguf', 'mmproj-gemma-4-E4B-it-f16.gguf',
     'ddf46c21d7078e95338cfc22306b19b276a29a5ad089023449dd54d4b6170a51'),
]


def verify(path, expected):
    digest = hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(4 << 20), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError(f'SHA-256 incorrecto: {path}')


def provision(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    for remote, name, sha in FILES:
        target = directory / name
        if target.exists():
            verify(target, sha)
        else:
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                part = Path(tmp) / name
                subprocess.run(['curl', '-q', '-fsSL', '--proto', '=https',
                                '--retry', '2', '--connect-timeout', '30',
                                '-o', str(part), BASE + remote], check=True)
                verify(part, sha)
                target.hardlink_to(part)
        print(name, sha, flush=True)


if __name__ == '__main__':
    provision(Path('/root/models'))
