#!/usr/bin/env python3
"""Read Grafana provisioning and verify a new CT through its real datasource."""
import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess

CHECK = r"""
import json, sqlite3, subprocess, sys
from urllib.parse import urlencode
from urllib.request import urlopen

ct, service, count, probes, docker = sys.argv[1:]
mounts = json.loads(subprocess.check_output(
    ['docker', 'inspect', '--format', '{{json .Mounts}}', 'grafana']))
path = next(m['Source'] for m in mounts if m['Destination'] == '/var/lib/grafana') + '/grafana.db'
with sqlite3.connect('file:' + path + '?mode=ro', uri=True) as db:
    dashboards = dict(db.execute(
        "select uid,title from dashboard where uid in ('proxmox-lxc-fleet','proxmox-lxc-details') and is_folder=0"))
    assert len(dashboards) == 2
    url, = db.execute("select url from data_source where type='prometheus' and is_default=1").fetchone()

def query(expr):
    with urlopen(url.rstrip('/') + '/api/v1/query?' + urlencode({'query': expr}), timeout=8) as response:
        payload = json.load(response)
    assert payload['status'] == 'success'
    return payload['data']['result']

selector = f'vmid="{ct}",service="{service}"'
inventory = f'ct_id="{ct}",service="{service}"'
checks = {
    f'lxc:cpu_inventory:expected{{{inventory}}} == 1': 1,
    f'up{{{selector}}} == 1': int(count),
    f'probe_success{{{selector}}} == 1': int(probes),
    f'lxc:cadvisor:required{{{inventory}}} == {docker}': 1,
}
for expr, expected in checks.items():
    assert len(query(expr)) == expected, expr
cpu, = query(f'lxc_cpu_capacity_cores{{ct_id="{ct}"}} > 0')
memory, = query(f'node_memory_MemTotal_bytes{{{selector}}} > 0')
docker_series = query(f'count(container_last_seen{{{selector},name!=""}})') if docker == '1' else []
if docker == '1':
    assert docker_series and int(docker_series[0]['value'][1]) > 0
print(json.dumps(dict(result='PASS', ct_id=int(ct), service=service, dashboards=dashboards,
                      targets_up=int(count), probes_up=int(probes), cpu_cores=float(cpu['value'][1]),
                      memory_bytes=int(float(memory['value'][1])),
                      containers=int(docker_series[0]['value'][1]) if docker_series else None)))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ct", type=int, required=True)
    parser.add_argument("--service", required=True)
    parser.add_argument("--docker", action="store_true")
    parser.add_argument("--probes", type=int, default=0)
    args = parser.parse_args()
    if args.ct < 100 or args.probes < 0 or not re.fullmatch(r"[a-z0-9-]+", args.service):
        parser.error("Provide a valid deployed CT, service and probe count")
    remote = shlex.join([
        "pct", "exec", "611", "--", "python3", "-", str(args.ct), args.service,
        str(1 + int(args.docker) + args.probes), str(args.probes), str(int(args.docker)),
    ])
    subprocess.run([
        "ssh", "-o", "UserKnownHostsFile=" + str(Path.home() / ".ssh/known_hosts"),
        "-o", "StrictHostKeyChecking=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6",
        "pve", remote,
    ], input=CHECK, text=True, timeout=60, check=True)


if __name__ == "__main__":
    main()
