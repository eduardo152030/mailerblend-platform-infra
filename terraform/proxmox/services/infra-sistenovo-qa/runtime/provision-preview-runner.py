"""Provision the dedicated Sistenovo QA Basic Auth account on its edge only."""

import hashlib
import os
import pathlib
import re
import secrets
import socket
import stat
import subprocess

if __name__ != '__main__':
    raise SystemExit('Run directly on the QA edge')

p=pathlib.Path('/etc/nginx/sistenovo-qa/preview.htpasswd')
user='sistenovo-qa-runner'
state=pathlib.Path('/root/sistenovo-qa-runner')
conf=subprocess.run(['nginx','-T'],capture_output=True,check=True).stdout.decode()
refs=re.findall(r'(?m)^\s*auth_basic_user_file\s+'+re.escape(str(p))+r'\s*;',conf)
assert len(refs)==1 and socket.gethostname() == 'edge-router'
vhost=pathlib.Path('/etc/nginx/conf.d/sistenovo-qa.conf').read_text()
block=vhost.split('server {')[1]
assert 'server_name qa-web.mailerblend.com;' in block and str(p) in block
assert 'allow 192.168.1.0/24;' in block and 'deny all;' in block
s=p.lstat()
assert stat.S_ISREG(s.st_mode) and s.st_uid==0 and stat.S_IMODE(s.st_mode)==0o640
original=p.read_bytes()
assert original and original.endswith(b'\n')
entry=user.encode()+b':'
assert not any(row.startswith(entry) for row in original.splitlines())
os.umask(0o077)
password=secrets.token_urlsafe(36)
row=entry+subprocess.run(['openssl','passwd','-6','-stdin'],input=password+'\n',text=True,capture_output=True,check=True).stdout.encode().strip()+b'\n'
assert row.startswith(entry+b'$6$') and row.count(b'\n')==1
state.mkdir(mode=0o700)
with (state/'preview.htpasswd.before').open('xb') as f:
    f.write(original)
with (state/'preview-pass').open('x') as f:
    f.write(password+'\n')
fd=os.open(p,os.O_WRONLY|os.O_APPEND|os.O_NOFOLLOW)
with os.fdopen(fd,'wb') as f:
    assert os.fstat(f.fileno()).st_ino==s.st_ino and p.read_bytes()==original
    f.write(row)
    f.flush()
    os.fsync(f.fileno())
assert p.read_bytes()==original+row and stat.S_IMODE(p.stat().st_mode)==0o640 and p.stat().st_uid==s.st_uid and p.stat().st_gid==s.st_gid
subprocess.run(['nginx','-t'],check=True,capture_output=True)
receipt=f'owner={s.st_uid}:{s.st_gid} mode=0640 before={hashlib.sha256(original).hexdigest()} after={hashlib.sha256(original+row).hexdigest()}'
(state/'change.txt').write_text(receipt+'\n')
print(receipt)
