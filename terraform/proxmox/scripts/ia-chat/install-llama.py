#!/usr/bin/env python3
"""PVE: instala solo630; reaplicación idéntica no escribe, recarga ni reinicia."""
import pathlib,subprocess,json,os
root=pathlib.Path(os.environ.get('IA_LOCAL_DIR','/root/ia-local'))
def run(*args,input=None):return subprocess.run(args,input=input,text=True,capture_output=True,check=True).stdout
ini=(root/'models.ini.template').read_text()
tuning=json.loads((root/'performance-tuning.json').read_text())
for alias, profile in tuning.items():
 header = '[' + alias + ']'
 if header not in ini:
  raise ValueError('Perfil no declarado: ' + alias)
 params = [key.replace('_','-') + ' = ' + str(profile[key])
           for key in ('threads','threads_batch','batch_size','ubatch_size')]
 ini=ini.replace(header, '\n'.join([header]+params))
def reconcile(path,text):
 existing=subprocess.run(['pct','exec','630','--','cat',path],text=True,capture_output=True)
 if existing.returncode==0 and existing.stdout==text:return False
 run('pct','exec','630','--','tee',path,input=text);return True
changed_ini=reconcile('/etc/llama/models.ini',ini)
changed_unit=reconcile('/etc/systemd/system/llama-server.service',(root/'llama-server.service').read_text())
if changed_unit:run('pct','exec','630','--','systemctl','daemon-reload')
enabled=subprocess.run(['pct','exec','630','--','systemctl','is-enabled','--quiet','llama-server']).returncode==0
active=subprocess.run(['pct','exec','630','--','systemctl','is-active','--quiet','llama-server']).returncode==0
if not enabled:run('pct','exec','630','--','systemctl','enable','llama-server')
if not active:run('pct','exec','630','--','systemctl','start','llama-server')
elif changed_ini or changed_unit:run('pct','exec','630','--','systemctl','restart','llama-server')
print(json.dumps({'changed_ini':changed_ini,'changed_unit':changed_unit,'service_restarted':active and (changed_ini or changed_unit),'active':run('pct','exec','630','--','systemctl','is-active','llama-server').strip()}))
