"""Aplicar en CT631 por stdin desde el worktree. Solo cambia el servicio open-webui."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import urllib.request

if len(sys.argv) == 1:
    source = Path(__file__).resolve()
    compose = source.parents[2] / 'services/infra-webui/compose/docker-compose.yml'
    subprocess.run(['ssh', '-o', 'UserKnownHostsFile='+str(Path.home()/'.ssh/known_hosts'),
                    '-o', 'StrictHostKeyChecking=yes', '-o', 'BatchMode=yes', 'pve',
                    'pct exec 631 -- python3 - apply'],
                   input='desired = '+repr(compose.read_bytes())+'\n'+source.read_text(),
                   text=True, check=True)
    sys.exit()

os.chdir('/opt/ia-chat')
os.umask(0o077)
path = Path('docker-compose.yml')
previous = path.read_bytes()
if previous != desired and hashlib.sha256(previous).hexdigest() != '0340ce1e9fb4a2be044980d2323b49a715e6e2bc54f396bec06fed57d71168f0':
    raise ValueError('Compose divergente')
db = 'data/webui.db'
model = 'gemma-4-e4b'


def compose(*args):
    subprocess.run(['docker', 'compose', *args], check=True)


def values():
    with sqlite3.connect('file:'+db+'?mode=ro', uri=True) as conn:
        return dict(conn.execute("SELECT key,value FROM config WHERE key IN "
                                 "('ui.default_models','models.default_metadata')"))


def up():
    compose('up', '-d', '--no-deps', '--pull', 'never', 'open-webui')
    for _ in range(90):
        time.sleep(2)
        try:
            with urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=3) as r:
                if json.load(r)['status']:
                    return
        except (OSError, EOFError):
            pass
    raise RuntimeError('WebUI sin salud')


def update(data):
    with sqlite3.connect(db) as conn:
        for key, value in data.items():
            conn.execute('UPDATE config SET value=?,updated_at=? WHERE key=?',
                         (value, int(time.time()), key))


old = values()
meta = json.loads(old['models.default_metadata'])
meta['capabilities']['vision'] = False
new = {'ui.default_models': json.dumps(model), 'models.default_metadata': json.dumps(meta)}
if previous != desired or any(json.loads(old[k]) != json.loads(v) for k,v in new.items()):
    backup = Path('/root/webui-before-e4b-'+str(time.time_ns()))
    backup.mkdir(mode=0o700)
    (backup/path).write_bytes(previous)
    compose('stop', 'open-webui')
    try:
        if values() != old:
            raise RuntimeError('Cambio concurrente')
        with sqlite3.connect(db) as src, sqlite3.connect(backup/'webui.db') as dst:
            src.backup(dst)
            if dst.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise RuntimeError('Copia inválida')
        path.write_bytes(desired)
        compose('config', '--quiet')
        update(new)
        up()
        if any(json.loads(values()[k]) != json.loads(v) for k,v in new.items()):
            raise RuntimeError('Configuración no persistida')
    except Exception:
        path.write_bytes(previous)
        if values() == new:
            update(old)
        up()
        raise
    print('Aplicado', backup)
else:
    print('Sin cambios')
