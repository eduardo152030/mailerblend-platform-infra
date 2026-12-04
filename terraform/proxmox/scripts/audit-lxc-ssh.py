#!/usr/bin/env python3
"""Read-only inventory and operator SSH audit. JSON goes to stdout."""
import argparse
import collections
import datetime
import json
import re
import subprocess
import tempfile
from pathlib import Path

import yaml

from lxc_ssh import public_key
from lxc_operator_ssh import (GateError, alias_status, atomic, connect, guest_status,
                              observe, pin_text, pve, read_private, require)

ROOT = Path(__file__).resolve().parents[1]


def inventory(directory):
    entries = {}
    for path in sorted(directory.glob('*.yml')):
        data = yaml.safe_load(path.read_text())
        service = data['service']
        require(service['vmid'] not in entries, 'INVENTORY_CTID_CONFLICT')
        entries[service['vmid']] = data
    require(entries, 'INVENTORY_EMPTY')
    return entries


def audit(entries, resources, args, key, identity):
    results = []
    observed = {}
    aliases = set()
    for resource in sorted(resources, key=lambda row: row['vmid']):
        ct = resource['vmid']
        name = resource.get('name', '')
        kind = resource['type']
        data = entries.get(ct) if kind == 'lxc' else None
        declared = data['service'] if data else {}
        alias = declared.get('name', name)
        row = dict(ct_id=ct, hostname=name, alias=alias, kind=kind,
                   node=resource['node'], state=resource['status'].upper(),
                   management_ip=None, managed=data is not None, findings=[])
        results.append(row)
        if kind != 'lxc':
            row.update(category='VM', result='NOT_LXC')
            continue
        aliases.add(alias)
        row['category'] = (
            'REHEARSAL' if 'rehearsal' in name else
            'QA' if name.endswith('-qa') else
            data.get('provisioning', {}).get('environment', 'LEGACY').upper() if data else
            'NOT_MANAGED'
        )
        if not data:
            row['findings'].append('NOT_MANAGED')
        if row['state'] == 'STOPPED':
            row['result'] = 'STOPPED'
            continue
        if row['node'] != args.node:
            row['result'] = 'NOT_VERIFIED'
            continue
        try:
            require(re.fullmatch(r'[a-z0-9][a-z0-9.-]*', alias), 'INVALID_ALIAS')
            expected = declared.get('ip')
            ip, guest = observe(args.pve_host, args.node, ct, key, args.pve_known_hosts,
                                expected.split('/')[0] if expected else None)
            row['management_ip'] = ip
            row['guest_checks'] = {
                'ssh_active': guest['active'],
                'authorized_key_present': guest['key'],
                'd062_permissions': guest['permissions'],
                'effective_policy': guest['policy'],
            }
            require(guest['hostname'] == alias, 'IDENTITY_MISMATCH')
            observed[ct] = guest
        except (GateError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
            row['result'] = str(exc) if isinstance(exc, GateError) else 'NOT_VERIFIED'

    counts = collections.Counter(row['management_ip'] for row in results)
    names = collections.Counter(row['alias'] for row in results if row['kind'] == 'lxc')
    for row in results:
        if row['ct_id'] not in observed or row['kind'] != 'lxc':
            continue
        ip, alias = row['management_ip'], row['alias']
        guest = observed[row['ct_id']]
        try:
            require(counts[ip] == 1, 'MANAGEMENT_IP_CONFLICT')
            require(names[alias] == 1, 'ALIAS_CONFLICT')
            guest_status(guest, hardened=False)
            body = pin_text(ip, guest['host_keys']).encode()
            pin_file = args.managed_dir / (alias + '.hosts')
            existing = read_private(pin_file)
            require(existing in (None, body), 'HOST_KEY_MISMATCH')
            alias_status(alias, args.ssh_config, ip, identity, pin_file if existing else None)
            with tempfile.TemporaryDirectory() as directory:
                pins = Path(directory) / 'hosts'
                atomic(pins, body)
                connect(ip, pins, identity)
                connect(alias, pins, config=args.ssh_config)
            row['result'] = 'PASS'
        except (GateError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
            row['result'] = str(exc) if isinstance(exc, GateError) else 'NOT_VERIFIED'
    live_cts = {row['ct_id'] for row in results if row['kind'] == 'lxc'}
    for ct, data in entries.items():
        if ct not in live_cts:
            results.append(dict(ct_id=ct, hostname=data['service']['name'], kind='lxc',
                                result='NOT_VERIFIED', findings=['NOT_IN_LIVE_INVENTORY']))
    # Only managed files can safely be declared orphaned. Personal aliases may
    # refer to VMs, external hosts, jump servers or alternate names.
    orphans = sorted(path.stem for path in args.managed_dir.glob('*.conf')
                     if path.stem not in aliases)
    return dict(observed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                node=args.node, results=results, orphan_aliases=orphans,
                counts=dict(collections.Counter(row['result'] for row in results)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--node', required=True, help='PVE node that executes pct via SSH')
    parser.add_argument('--pve-host', default='pve')
    parser.add_argument('--public-key', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, default=ROOT / 'inventory/services')
    parser.add_argument('--ssh-config', type=Path, default=Path.home() / '.ssh/config')
    parser.add_argument('--managed-dir', type=Path, default=Path.home() / '.ssh/lxc-provisioning')
    parser.add_argument('--pve-known-hosts', type=Path, default=Path.home() / '.ssh/known_hosts')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    args.managed_dir = args.managed_dir.expanduser().absolute()
    args.ssh_config = args.ssh_config.expanduser().absolute()
    try:
        require(args.public_key.suffix == '.pub', 'EXPECTED_PUBLIC_KEY')
        source = args.public_key.expanduser().absolute()
        key, _ = public_key(source.read_text())
        resources = pve(args.pve_host, ['pvesh', 'get', '/cluster/resources', '--type', 'vm',
                                       '--output-format', 'json'], args.pve_known_hosts)
        report = audit(inventory(args.inventory), resources, args, key, source.with_suffix(''))
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        reason = str(exc) if isinstance(exc, GateError) else type(exc).__name__
        parser.exit(2, f'SSH audit BLOCKED: {reason}\n')
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for row in report['results']:
            details = ', '.join(row.get('findings', []))
            print(row['ct_id'], row['hostname'], row.get('category', ''),
                  row.get('state', ''), row.get('management_ip') or '-',
                  row['result'], details)
        for alias in report['orphan_aliases']:
            print(alias, 'ORPHAN_ALIAS')
        print(json.dumps(report['counts'], sort_keys=True))
    return any(row['result'] not in {'PASS', 'NOT_LXC', 'STOPPED'}
               or row.get('findings') for row in report['results']) or bool(report['orphan_aliases'])


if __name__ == '__main__':
    raise SystemExit(main())
