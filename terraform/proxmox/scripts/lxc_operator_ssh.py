"""Operator-side SSH acceptance shared by provisioning and the fleet audit."""
import collections
import datetime
import fcntl
import hashlib
import ipaddress
import json
import os
import re
import shlex
import socket
import subprocess
import tempfile
from pathlib import Path

from lxc_ssh import public_key


class GateError(ValueError):
    """A safe, structured reason for withholding acceptance."""


def require(condition, reason):
    if not condition:
        raise GateError(reason)


def command(args, **kwargs):
    return subprocess.run(args, capture_output=True, text=True, timeout=30,
                          env={**os.environ, 'LC_ALL': 'C'}, **kwargs)


STRICT = [
    '-oStrictHostKeyChecking=yes', '-oBatchMode=yes',
    '-oPreferredAuthentications=publickey', '-oPasswordAuthentication=no',
    '-oKbdInteractiveAuthentication=no', '-oIdentitiesOnly=yes',
    '-oControlPath=none', '-oClearAllForwardings=yes',
    '-oForwardAgent=no', '-oForwardX11=no', '-oUpdateHostKeys=no',
    '-oConnectTimeout=5', '-oPermitLocalCommand=no',
]


def pve(host, args, known, body=None):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.@_-]*', host), 'INVALID_PVE_HOST')
    result = command(['ssh', *STRICT, '-oUserKnownHostsFile=' + str(known),
                      '--', host, shlex.join(args)], input=body)
    require(result.returncode == 0, 'PVE_UNAVAILABLE')
    return json.loads(result.stdout)


# This program runs through the trusted PVE console. Only public identity and
# effective settings cross the channel. It makes no guest configuration changes.
GUEST = r"""
import json, os, shlex, stat, subprocess, sys
from pathlib import Path

key, interface, context = json.load(sys.stdin)
def run(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=5)

folder = Path('/root/.ssh')
keys = folder / 'authorized_keys'
permissions = False
found = False
if keys.is_file() and not keys.is_symlink() and not folder.is_symlink():
    for line in keys.read_text().splitlines():
        try:
            fields = shlex.split(line, comments=True)
        except ValueError:
            continue
        if key.split() in [fields[:2], fields[1:3]]:
            found = True
    permissions = all((p.stat().st_uid, p.stat().st_gid, stat.S_IMODE(p.stat().st_mode))
                      == (0, 0, mode) for p, mode in [(folder, 0o700), (keys, 0o600)])
ip = run('ip', '-j', '-4', 'addr', 'show', 'dev', interface)
addr = [a['local'] for link in json.loads(ip.stdout or '[]')
        for a in link.get('addr_info', []) if a.get('scope') == 'global']
active = run('systemctl', 'is-active', 'ssh.service').stdout.strip() == 'active'
policy = {}
if Path('/usr/sbin/sshd').is_file() and active:
    result = run('/usr/sbin/sshd', '-T', '-C', context)
    if result.returncode == 0:
        names = {'permitrootlogin', 'passwordauthentication',
                 'kbdinteractiveauthentication', 'pubkeyauthentication'}
        policy = dict(line.split(None, 1) for line in result.stdout.splitlines()
                      if line.split() and line.split()[0] in names)
print(json.dumps(dict(hostname=Path('/etc/hostname').read_text().strip(),
    addresses=addr, active=active, key=found, permissions=permissions,
    policy=policy, host_keys=[p.read_text().strip() for p in
    sorted(Path('/etc/ssh').glob('ssh_host_*_key.pub')) if p.is_file()])))
"""


def observe(host, node, ct, key, known, expected_ip=None):
    require(re.fullmatch(r'[\w.-]+', node), 'INVALID_NODE')
    prefix = f'/nodes/{node}/lxc/{int(ct)}'
    cfg = pve(host, ['pvesh', 'get', prefix + '/config', '--output-format', 'json'], known)
    status = pve(host, ['pvesh', 'get', prefix + '/status/current', '--output-format', 'json'], known)
    require(int(status.get('vmid', ct)) == int(ct), 'IDENTITY_MISMATCH')
    require(status['status'] != 'stopped', 'STOPPED')
    require(status['status'] == 'running', 'NOT_VERIFIED')
    net = dict(part.split('=', 1) for part in cfg.get('net0', '').split(',') if '=' in part)
    require(re.fullmatch(r'[a-zA-Z0-9_.-]+', net.get('name', ''))
            and net.get('ip'), 'MANAGEMENT_INTERFACE_UNKNOWN')
    ip = expected_ip
    if net['ip'] != 'dhcp':
        configured = str(ipaddress.IPv4Interface(net['ip']).ip)
        require(not ip or ip == configured, 'MANAGEMENT_IP_MISMATCH')
        ip = configured
    # Without a known DHCP lease the initial probe supplies a placeholder
    # context. Re-evaluate the policy with the actual route before acceptance.
    def inspect(address):
        client = '127.0.0.1'
        if address:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect((address, 22))
                client = sock.getsockname()[0]
        context = f'user=root,host={client},addr={client},laddr={address or client},lport=22'
        return pve(host, ['pct', 'exec', str(ct), '--', 'python3', '-c', GUEST],
                   known, json.dumps([key, net['name'], context]))

    guest = inspect(ip)
    if not ip:
        require(len(guest['addresses']) == 1, 'MANAGEMENT_IP_AMBIGUOUS')
        ip = str(ipaddress.IPv4Address(guest['addresses'][0]))
        guest = inspect(ip)
    require(ip in guest['addresses'], 'MANAGEMENT_IP_MISMATCH')
    require(guest['hostname'] == cfg['hostname'], 'IDENTITY_MISMATCH')
    return ip, guest


def pin_text(ip, keys):
    supported = {'ssh-ed25519', 'ssh-rsa', 'ecdsa-sha2-nistp256',
                 'ecdsa-sha2-nistp384', 'ecdsa-sha2-nistp521'}
    parsed = {public_key(key)[0] for key in keys if key.split() and key.split()[0] in supported}
    require(parsed, 'HOST_KEY_MISSING')
    return ''.join(f'{ip} {key}\n' for key in sorted(parsed))


def guest_status(guest, hardened):
    require(guest['active'], 'SSH_UNAVAILABLE')
    require(guest['key'], 'KEY_MISSING')
    require(guest['permissions'] or not hardened, 'KEY_PERMISSIONS')
    if hardened:
        policy = guest['policy']
        require(policy.get('permitrootlogin') in {'without-password', 'prohibit-password'}
                and policy.get('pubkeyauthentication') == 'yes'
                and policy.get('passwordauthentication') == 'no'
                and policy.get('kbdinteractiveauthentication') == 'no', 'SSH_POLICY_MISMATCH')


def connect(destination, pins, identity=None, config=None):
    args = ['ssh', '-v', *STRICT, '-oGlobalKnownHostsFile=none',
            '-oUserKnownHostsFile=' + str(pins), '-oKnownHostsCommand=none',
            '-oVerifyHostKeyDNS=no']
    if config is not None and config != Path.home() / '.ssh/config':
        args += ['-F', str(config)]
    if identity is not None:
        args += ['-F', '/dev/null', '-i', str(identity), '-p', '22', '-l', 'root']
    result = command(args + ['--', destination, 'true'])
    if result.returncode:
        message = result.stderr.lower()
        if 'host key' in message or 'host identification' in message:
            raise GateError('HOST_KEY_MISMATCH')
        if 'permission denied' in message:
            raise GateError('AUTH_FAILED')
        raise GateError('SSH_UNAVAILABLE')
    require(re.search(r'using "publickey"|Authentication succeeded \(publickey\)',
                      result.stderr), 'AUTH_FAILED')


def effective(alias, config):
    opts = [] if config == Path.home() / '.ssh/config' else ['-F', str(config)]
    result = command(['ssh', '-vvG', *opts, '--', alias])
    require(result.returncode == 0, 'ALIAS_CONFIG_ERROR')
    fields = collections.defaultdict(list)
    for line in result.stdout.splitlines():
        name, _, value = line.partition(' ')
        fields[name].append(value)
    definitions = re.findall(r'Applying options for (.+)', result.stderr)
    count = sum(alias.lower() in pattern.lower().split() for pattern in definitions)
    require(count <= 1, 'ALIAS_CONFLICT')
    return fields, count


def alias_status(alias, config, ip, identity, pins=None):
    fields, count = effective(alias, config)
    require(count or fields['hostname'] != [alias], 'ALIAS_MISSING')
    require(fields['hostname'] == [ip] and fields['user'] == ['root']
            and fields['port'] == ['22'] and not fields['proxyjump']
            and not fields['proxycommand'] and not fields['hostkeyalias']
            and not fields['certificatefile']
            and fields['canonicalizehostname'] == ['false']
            and fields['identitiesonly'] == ['yes']
            and [Path(p).expanduser() for p in fields['identityfile']] == [identity],
            'ALIAS_MISMATCH')
    if pins is not None:
        require(fields['userknownhostsfile'] == [str(pins)]
                and fields['globalknownhostsfile'] == ['none']
                and not fields['knownhostscommand']
                and fields['verifyhostkeydns'] == ['false'], 'ALIAS_MISMATCH')
    require(fields['stricthostkeychecking'] in (['true'], ['yes'])
                and fields['batchmode'] in (['true'], ['yes'])
                and fields['passwordauthentication'] == ['no']
                and fields['kbdinteractiveauthentication'] == ['no'],
                'ALIAS_MISMATCH')


def digest(body):
    return hashlib.sha256(body).hexdigest()


def path_token(path):
    value = str(path)
    require(re.fullmatch(r'/[\w./-]+', value), 'UNSAFE_LOCAL_PATH')
    return value


def read_private(path):
    require(not path.is_symlink(), 'UNSAFE_LOCAL_PATH')
    if not path.exists():
        return None
    status = path.stat()
    require(path.is_file() and status.st_uid == os.getuid() and not status.st_mode & 0o022,
            'UNSAFE_LOCAL_PATH')
    return path.read_bytes()


def atomic(path, body):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def install_alias(alias, ip, identity, config, managed, body, *, dry_run=False):
    """Manage a dedicated fragment. Keep any already working personal alias."""
    require(re.fullmatch(r'[a-z0-9][a-z0-9.-]*', alias), 'INVALID_ALIAS')
    config = config.expanduser().absolute()
    managed = managed.expanduser().absolute()
    identity = identity.expanduser().absolute()
    fragment = managed / (alias + '.conf')
    pins = managed / (alias + '.hosts')
    require(not managed.is_symlink() and not config.is_symlink(), 'UNSAFE_LOCAL_PATH')
    require(config.is_file(), 'ALIAS_CONFIG_MISSING')
    config_body = read_private(config).decode()
    require(re.search(r'^\s*Include\s+' + re.escape(str(managed / '*.conf')) + r'\s*$',
                      config_body, re.M | re.I), 'MANAGED_INCLUDE_MISSING')
    rendered = (f'# Managed by LXC provisioning\nHost {alias}\n'
                f'    HostName {ip}\n    User root\n    Port 22\n'
                f'    IdentityFile {path_token(identity)}\n    IdentitiesOnly yes\n'
                f'    UserKnownHostsFile {path_token(pins)}\n'
                '    GlobalKnownHostsFile none\n    KnownHostsCommand none\n'
                '    VerifyHostKeyDNS no\n'
                '    StrictHostKeyChecking yes\n    BatchMode yes\n'
                '    PasswordAuthentication no\n    KbdInteractiveAuthentication no\n'
                '    UpdateHostKeys no\n    PreferredAuthentications publickey\n').encode()
    if dry_run:
        original = read_private(fragment)
        existing_pin = read_private(pins)
        require(original in (None, rendered), 'ALIAS_CONFLICT')
        require(existing_pin in (None, body), 'HOST_KEY_MISMATCH')
        try:
            alias_status(alias, config, ip, identity, pins if original else None)
        except GateError as exc:
            if str(exc) != 'ALIAS_MISSING':
                raise
            return 'ALIAS_PLANNED'
        return 'ALIAS_PRESENT'
    managed.mkdir(mode=0o700, exist_ok=True)
    require(managed.stat().st_uid == os.getuid() and not managed.stat().st_mode & 0o022,
            'UNSAFE_LOCAL_PATH')
    lock = os.open(managed / '.lock', os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    with os.fdopen(lock, 'rb') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        original = read_private(fragment)
        existing_pin = read_private(pins)
        require(original in (None, rendered), 'ALIAS_CONFLICT')
        require(existing_pin in (None, body), 'HOST_KEY_MISMATCH')
        backup = None
        try:
            try:
                alias_status(alias, config, ip, identity, pins if original else None)
            except GateError as exc:
                if str(exc) != 'ALIAS_MISSING' or original is not None:
                    raise
                backup = Path(tempfile.mkdtemp(prefix=alias + '.backup-', dir=managed))
                atomic(backup / 'before.json', json.dumps({
                    'alias': alias, 'had_pins': existing_pin is not None,
                    'fragment_sha256': digest(rendered), 'pins_sha256': digest(body),
                }).encode())
                if existing_pin is not None:
                    atomic(backup / 'pins', existing_pin)
                if existing_pin is None:
                    atomic(pins, body)
                atomic(fragment, rendered)
            if original is not None:
                require(existing_pin is not None, 'HOST_KEY_MISSING')
            alias_status(alias, config, ip, identity, pins if fragment.exists() else None)
            # Test the actual selected configuration, with the fresh trusted pin.
            with tempfile.TemporaryDirectory() as directory:
                current = Path(directory) / 'hosts'
                atomic(current, body)
                connect(alias, current, config=config)
                if fragment.exists():
                    connect(alias, pins, config=config)
        except BaseException:
            if backup is not None:
                fragment.unlink(missing_ok=True)
                if existing_pin is None:
                    pins.unlink(missing_ok=True)
            raise
    return {'changed': backup is not None, 'backup': str(backup) if backup else None}


def rollback_alias(backup):
    backup = backup.expanduser().absolute()
    managed = backup.parent
    require(not managed.is_symlink() and not backup.is_symlink(), 'UNSAFE_LOCAL_PATH')
    lock = os.open(managed / '.lock', os.O_NOFOLLOW | os.O_RDWR)
    with os.fdopen(lock, 'rb') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        before = json.loads(read_private(backup / 'before.json'))
        alias = before['alias']
        require(re.fullmatch(r'[a-z0-9][a-z0-9.-]*', alias)
                and backup.name.startswith(alias + '.backup-'), 'INVALID_BACKUP')
        fragment = managed / (alias + '.conf')
        pins = managed / (alias + '.hosts')
        old_fragment = read_private(fragment)
        existing = read_private(pins)
        had_pins = before['had_pins']
        require((old_fragment is None or digest(old_fragment) == before['fragment_sha256'])
                and (existing is None or digest(existing) == before['pins_sha256']),
                'LOCAL_CONFIG_CHANGED')
        if had_pins:
            saved = read_private(backup / 'pins')
            require(saved is not None and digest(saved) == before['pins_sha256'],
                    'INVALID_BACKUP')
            if existing is None:
                atomic(pins, saved)
        fragment.unlink(missing_ok=True)
        if not had_pins:
            pins.unlink(missing_ok=True)


def require_receipt(receipt):
    gate = receipt.get('ssh_operator_access', {})
    require(gate.get('result') == 'PASS' and gate.get('ct_id') == receipt['ct_id']
            and gate.get('hostname') == receipt['service']
            and gate.get('direct_public_key') == gate.get('alias_public_key') == 'PASS'
            and all(gate.get(field) for field in ('station', 'ip', 'key_fingerprint',
                                                 'host_pins_sha256', 'observed_at_utc')),
            'OPERATOR_SSH_NOT_VERIFIED')


def check_conflicts(host, known, ct, alias, ip):
    # Compare declared PVE net0 addresses including stopped resources. DHCP
    # collisions on the wire are also covered by the pinned direct connection.
    source = r'''
import ipaddress, json, subprocess, sys
ct, alias, ip = sys.argv[1:]
def get(path, *args):
    return json.loads(subprocess.check_output(
        ['pvesh', 'get', path, *args, '--output-format', 'json']))
conflicts = []
for resource in get('/cluster/resources', '--type', 'vm'):
    if resource['type'] not in {'lxc', 'qemu'} or str(resource['vmid']) == ct:
        continue
    if resource.get('name', '').lower() == alias:
        conflicts.append('ALIAS_CONFLICT')
    if resource['type'] != 'lxc':
        continue
    path = '/nodes/{node}/lxc/{vmid}/config'.format(**resource)
    fields = get(path).get('net0', '').split(',')
    for field in fields:
        if field.startswith('ip=') and field[3:] not in {'dhcp', 'manual'}:
            if str(ipaddress.IPv4Interface(field[3:]).ip) == ip:
                conflicts.append('MANAGEMENT_IP_CONFLICT')
print(json.dumps(conflicts))
'''
    conflicts = pve(host, ['python3', '-c', source, str(ct), alias, ip], known)
    require(not conflicts, conflicts[0] if conflicts else '')


def operator_gate(root, declared, node, host, station, config, managed, known, dry_run, key_source=None):
    service = declared['service']
    bootstrap = root / 'ssh'
    data = json.loads((bootstrap / 'bootstrap.json').read_text())
    receipt = json.loads((bootstrap / 'verified.json').read_text())
    key, fingerprint = public_key((bootstrap / 'owner.pub').read_text())
    require(socket.gethostname() == station, 'OPERATOR_STATION_MISMATCH')
    require(receipt.get('result') == 'PASS' and receipt.get('ct_id') == service['vmid']
            and receipt.get('key_fingerprint') == fingerprint == data['key_fingerprint'],
            'BOOTSTRAP_NOT_VERIFIED')
    source = (key_source or Path(data['owner_public_key_file'])).expanduser().absolute()
    require(source.suffix == '.pub' and not source.is_symlink(), 'EXPECTED_PUBLIC_KEY')
    require(public_key(source.read_text())[1] == fingerprint, 'OPERATOR_KEY_MISMATCH')
    identity = source.with_suffix('')
    expected = service.get('ip')
    ip, guest = observe(host, node, service['vmid'], key, known,
                        expected.split('/')[0] if expected else None)
    require(guest['hostname'] == service['name'], 'IDENTITY_MISMATCH')
    guest_status(guest, hardened=True)
    body = pin_text(ip, guest['host_keys']).encode()
    require(body == (bootstrap / 'known_hosts').read_bytes(), 'HOST_KEY_MISMATCH')
    check_conflicts(host, known, service['vmid'], service['name'], ip)
    with tempfile.TemporaryDirectory() as directory:
        pins = Path(directory) / 'hosts'
        atomic(pins, body)
        connect(ip, pins, identity)
    alias = install_alias(service['name'], ip, identity, config, managed, body, dry_run=dry_run)
    return {
        'result': 'DRY_RUN' if dry_run else 'PASS', 'ct_id': service['vmid'],
        'hostname': service['name'], 'ip': ip, 'station': station,
        'key_fingerprint': fingerprint, 'host_pins_sha256': hashlib.sha256(body).hexdigest(),
        'direct_public_key': 'PASS', 'alias': alias,
        'checks': {
            'ct_identity': 'PASS', 'management_ip': 'PASS', 'ssh_service': 'PASS',
            'authorized_key': 'PASS', 'key_ownership_and_mode': 'PASS',
            'effective_d062_policy': 'PASS', 'host_identity': 'PASS',
            'inventory_and_alias_conflicts': 'PASS',
        },
        'alias_public_key': 'PENDING' if dry_run else 'PASS',
        'observed_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Restore an operator alias backup')
    parser.add_argument('--rollback', type=Path, required=True)
    args = parser.parse_args()
    rollback_alias(args.rollback)
