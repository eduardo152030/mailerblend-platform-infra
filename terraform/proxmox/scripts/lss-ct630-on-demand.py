#!/usr/bin/env python3
"""Stage, activate or roll back the authorized LSS QA CT630 inference lane."""
import argparse
import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TRANSPORT = ROOT / "services/infra-sistenovo-qa/lss/inference/transport"
INSTALL_MAP = TRANSPORT / "on-demand/install-map.json"
MIN_AVAILABLE_KIB = 22_020_096
SSH = [
    "ssh", "-o", "UserKnownHostsFile=" + str(Path.home() / ".ssh/known_hosts"),
    "-o", "StrictHostKeyChecking=yes", "-o", "BatchMode=yes", "pve",
]


def read_map():
    return json.loads(INSTALL_MAP.read_text())


def build_payload(mode):
    mapping = read_map()
    sources = set(mapping["pve"]) | set(mapping["ct630"]) | set(mapping["ct630_supervisor_read_only_copies"])
    files = {}
    for source in sources:
        path = TRANSPORT / source
        if not path.is_file():
            raise SystemExit(f"Missing install source: {source}")
        files[source] = base64.b64encode(path.read_bytes()).decode()
    return {"mode": mode, "map": mapping, "files": files, "min_available_kib": MIN_AVAILABLE_KIB}


def remote_program(mode):
    return "payload = " + repr(build_payload(mode)) + "\n" + REMOTE


def dry_run():
    mapping = read_map()
    return {
        "mode": "dry-run", "network": "NONE", "ssh": SSH,
        "pve_files": sorted(mapping["pve"].values()),
        "ct630_files": sorted([*mapping["ct630"].values(), *mapping["ct630_supervisor_read_only_copies"].values()]),
        "mutations": "NONE",
    }


REMOTE = r'''
import base64
import hashlib
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
from uuid import uuid4
from contextlib import contextmanager
import fcntl


@contextmanager
def locked(path):
    with path.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        try:
            yield stream
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)

MAP = payload["map"]
FILES = payload["files"]
MODE = payload["mode"]
BACKUP = Path("/root/lss-on-demand-backup")
MANIFEST = BACKUP / "manifest.json"
LLAMA_UNIT = "/etc/systemd/system/llama-server.service"
DROPIN = "/etc/systemd/system/llama-server.service.d/loopback.conf"
RELAY = "/opt/infra-llm/lss-qa/ct630-relay.py"
MARKER = "/opt/infra-llm/lss-qa/on-demand-enabled"
ATTEST = "/etc/lss-capacity/admission-verified"


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def root_integrity():
    status = run(["passwd", "-S", "root"], capture_output=True, text=True).stdout.strip()
    line = next(line for line in Path("/etc/shadow").read_text().splitlines() if line.startswith("root:"))
    return status, hashlib.sha256(line.encode()).hexdigest()


def backup_targets():
    if MANIFEST.exists():
        return
    saved = {}
    for name in sorted({LLAMA_UNIT, DROPIN, RELAY, *MAP["ct630"].values()}):
        result = subprocess.run(["pct", "exec", "630", "--", "cat", name], capture_output=True)
        if result.returncode == 0:
            mode = subprocess.run(["pct", "exec", "630", "--", "stat", "-c", "%a", name],
                                  capture_output=True, text=True, check=True).stdout.strip()
            saved[name] = {"data": base64.b64encode(result.stdout).decode(), "mode": int(mode, 8)}
    for name in MAP["pve"].values():
        path = Path(name)
        if path.is_file():
            saved[name] = {"data": base64.b64encode(path.read_bytes()).decode(),
                           "mode": path.stat().st_mode & 0o777}
    BACKUP.mkdir(mode=0o700, parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(saved))


def write_local(name, data, mode, backup=True):
    path = Path(name)
    if backup:
        backup_targets()
    if path.is_file() and path.read_bytes() == data and (path.stat().st_mode & 0o777) == mode:
        return False
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp-" + uuid4().hex)
    temporary.write_bytes(data)
    temporary.chmod(mode)
    os.replace(temporary, path)
    return True


def restore_ct_file(name):
    entry = json.loads(MANIFEST.read_text()).get(name)
    if not entry:
        return False
    ct_write(name, base64.b64decode(entry["data"]), entry["mode"])
    return True


def ct_program(source):
    return "import base64,json,os\nfrom pathlib import Path\nfrom uuid import uuid4\n" + source


def ct_write(name, data, mode):
    backup_targets()
    program = ct_program(
        "p=Path(" + repr(name) + "); d=" + repr(data) + "\n"
        "if p.is_file() and p.read_bytes()==d and (p.stat().st_mode & 0o777)==" + repr(mode) + ": raise SystemExit(0)\n"
        "p.parent.mkdir(mode=0o755,parents=True,exist_ok=True)\n"
        "t=p.with_name(p.name+'.tmp-'+uuid4().hex); t.write_bytes(d); t.chmod(" + repr(mode) + "); os.replace(t,p)\n"
    )
    run(["pct", "exec", "630", "--", "python3", "-"], input=program.encode())


def ct_exists(name):
    return subprocess.run(["pct", "exec", "630", "--", "test", "-e", name]).returncode == 0


def ct_system(*args):
    run(["pct", "exec", "630", "--", "systemctl", *args])


def ct_active(name):
    return subprocess.run(["pct", "exec", "630", "--", "systemctl", "is-active", name],
                          capture_output=True, text=True).stdout.strip() == "active"


def install_ct630():
    for source, target in MAP["ct630"].items():
        if target.endswith("broker.env") and ct_exists(target):
            continue
        ct_write(target, base64.b64decode(FILES[source]), 0o755 if target.endswith(".py") else 0o644)
    for source, target in MAP["ct630_supervisor_read_only_copies"].items():
        ct_write(target, base64.b64decode(FILES[source]), 0o644)
    key_data = subprocess.check_output(["pct", "exec", "630", "--", "cat", "/etc/llama/api.key"])
    ct_write("/etc/lss-inference-supervisor/credentials/llama.key", key_data, 0o600)


def generate_credentials():
    changed = False
    root = Path("/etc/lss-capacity")
    ca, certs = root / "ca", root / "credentials"
    ca.mkdir(mode=0o700, parents=True, exist_ok=True)
    certs.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not (ca / "ca.key").exists():
        changed = True
        run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
             "-nodes", "-subj", "/CN=LSS-QA capacity CA", "-days", "3650",
             "-keyout", str(ca / "ca.key"), "-out", str(ca / "ca.crt")])
    write_local(str(certs / "client-ca.pem"), (ca / "ca.crt").read_bytes(), 0o600)
    for name, extra in (("server", ["-addext", "subjectAltName=IP:192.168.1.100"]), ("client", [])):
        key, csr, cert = certs / (name + ".key"), certs / (name + ".csr"), certs / (name + ".crt")
        if name == "server" and cert.exists():
            san = run(["openssl", "x509", "-in", str(cert), "-noout", "-ext", "subjectAltName"],
                      capture_output=True, text=True).stdout
            if "192.168.1.100" not in san:
                changed = True
                cert.unlink()
        if cert.exists():
            continue
        changed = True
        run(["openssl", "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
             "-nodes", "-subj", "/CN=" + name, "-keyout", str(key), "-out", str(csr), *extra])
        run(["openssl", "x509", "-req", "-in", str(csr), "-CA", str(ca / "ca.crt"),
             "-CAkey", str(ca / "ca.key"), "-CAcreateserial", "-days", "825",
             "-copy_extensions", "copy", "-out", str(cert)])
    fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert((certs / "client.crt").read_text())).hexdigest()
    write_local(str(certs / "client.sha256"), (fingerprint + "\n").encode(), 0o600)
    for source, target in (("ca/ca.crt", "broker-ca.pem"), ("credentials/client.crt", "client.crt"),
                           ("credentials/client.key", "client.key")):
        destination = "/etc/lss-inference-supervisor/credentials/" + target
        if not ct_exists(destination):
            ct_write(destination, (root / source).read_bytes(), 0o600)
    for path in (ca / "ca.key", certs / "server.key", certs / "client.key"):
        path.chmod(0o600)
    return changed


FRESHNESS_CHECK = (
    "import os,subprocess,time\n"
    "pid=subprocess.check_output(['systemctl','show','-p','MainPID','--value','lss-shared-ingress.service'],text=True).strip()\n"
    "assert pid and pid!='0','shared ingress not running'\n"
    "base='/opt/lss-inference-supervisor/transport/on-demand/'\n"
    "latest=max(os.stat(base+'shared_ingress_server.py').st_mtime,os.stat(base+'shared_ingress.py').st_mtime)\n"
    "uptime=float(open('/proc/uptime').read().split()[0]); ticks=os.sysconf('SC_CLK_TCK')\n"
    "stat=open(f'/proc/{pid}/stat').read(); started=time.time()-uptime+int(stat[stat.rfind(')')+2:].split()[19])/ticks\n"
    "assert started >= latest,'shared ingress running stale validator'\n"
)


def ingress_needs_restart():
    result = subprocess.run(["pct", "exec", "630", "--", "python3", "-c", FRESHNESS_CHECK],
                            capture_output=True, text=True)
    return result.returncode != 0


def verify_ingress():
    program = ct_program(
        FRESHNESS_CHECK
        + "import json,urllib.request\n"
        "r=urllib.request.urlopen(urllib.request.Request('http://192.168.1.67:8080/v1/models',"
        "headers={'Authorization':'Bearer '+Path('/etc/llama/api.key').read_text().strip()}),timeout=10)\n"
        "d=json.load(r); assert any(m['id']=='gemma-4-e4b' for m in d['data'])\n"
        "print(json.dumps({'ingress':'VERIFIED'}))\n"
    )
    run(["pct", "exec", "630", "--", "python3", "-"], input=program.encode())


@contextmanager
def admission_lock():
    proc = subprocess.Popen(
        ["pct", "exec", "630", "--", "python3", "-c",
         "import fcntl,sys; f=open('/var/lib/lss-inference-supervisor/request.lock','a'); "
         "fcntl.flock(f,fcntl.LOCK_EX); sys.stdout.write('READY\\n'); sys.stdout.flush(); "
         "sys.stdin.read(); fcntl.flock(f,fcntl.LOCK_UN)"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        if proc.stdout.readline().strip() != "READY":
            raise RuntimeError("Could not acquire CT630 admission lock")
        yield
    finally:
        if proc.stdin:
            proc.stdin.close()
        proc.wait(timeout=10)


def stage():
    run(["pct", "exec", "630", "--", "install", "-d", "-o", "lss-inference-supervisor", "-g", "lss-inference-supervisor",
         "-m", "0700", "/var/lib/lss-inference-supervisor"])
    with locked(Path("/root/lss-on-demand.lock")), admission_lock():
        return _stage()


def _stage():
    ensure_idle()
    backup_targets()
    for source, target in MAP["pve"].items():
        if target.endswith("broker.env") and Path(target).exists():
            continue
        write_local(target, base64.b64decode(FILES[source]), 0o755 if target.endswith(".py") else 0o644)
    credentials_changed = generate_credentials()
    run(["systemd-sysusers"])
    run(["pct", "exec", "630", "--", "systemd-sysusers"])
    run(["pct", "exec", "630", "--", "install", "-d", "-o", "lss-inference-supervisor", "-g", "lss-inference-supervisor",
         "-m", "0700", "/var/lib/lss-inference-supervisor"])
    install_ct630()
    run(["systemctl", "daemon-reload"])
    ct_system("daemon-reload")
    if credentials_changed:
        run(["systemctl", "try-restart", "lss-capacity.service"])
    exec_start = subprocess.run(["pct", "exec", "630", "--", "systemctl", "show", "llama-server.service", "-p", "ExecStart"],
                                capture_output=True, text=True, check=True).stdout
    if (ct_active("lss-shared-ingress.service") and "--port 8081" in exec_start
            and not ingress_needs_restart()):
        verify_ingress()
        print(json.dumps({"stage": "UNCHANGED"}))
        return
    was_active = ct_active("lss-shared-ingress.service")
    ct_system("stop", "llama-server.service")
    try:
        ct_system("start", "llama-server.service")
        ct_system("enable", "--now", "lss-shared-ingress.service")
        ct_system("restart", "llama-server.service")
        ct_system("enable", "--now", "lss-shared-ingress.service")
        ct_system("restart", "lss-shared-ingress.service")
        verify_ingress()
    except Exception:
        restore_ct_file(LLAMA_UNIT)
        if DROPIN in json.loads(MANIFEST.read_text()):
            restore_ct_file(DROPIN)
        else:
            run(["pct", "exec", "630", "--", "rm", "-f", DROPIN])
        ct_system("daemon-reload")
        if was_active:
            ct_system("start", "lss-shared-ingress.service")
        ct_system("start", "llama-server.service")
        verify_ingress()
        raise
    print(json.dumps({"stage": "INGRESS_READY", "broker": "INACTIVE"}))


def available_kib():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1])
    raise RuntimeError("MemAvailable unavailable")


def ensure_idle():
    for name in ("/var/lib/lss-inference-supervisor/request.json",
                 "/var/lib/lss-inference-supervisor/consumer.json"):
        if ct_exists(name):
            raw = subprocess.check_output(["pct", "exec", "630", "--", "cat", name], text=True)
            if json.loads(raw) is not None:
                raise RuntimeError("Active or uncertain inference state: " + name)
    if ct_exists("/opt/infra-llm/lss-qa/guarded-window"):
        raise RuntimeError("Manual guarded window is active")
    journal = Path("/var/lib/lss-capacity/broker.json")
    if journal.exists() and json.loads(journal.read_text()).get("lease") is not None:
        raise RuntimeError("Capacity lease is active")


def initialize_broker():
    state = Path("/var/lib/lss-capacity")
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    run(["chown", "lss-capacity:lss-capacity", str(state)])
    if not (state / "broker.json").exists():
        run(["runuser", "-u", "lss-capacity", "--", "python3", "/opt/lss-capacity/capacity_broker.py", "--initialize"])


def test_reservation():
    program = ct_program(
        "import importlib.util,sys\nfrom pathlib import Path\nfrom uuid import uuid4\n"
        "sys.path.insert(0,'/opt/lss-inference-supervisor/transport/on-demand')\n"
        "s=importlib.util.spec_from_file_location('sup','/opt/lss-inference-supervisor/transport/on-demand/inference_supervisor.py')\n"
        "m=importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
        "c=m.ReservationClient('https://192.168.1.100:8446',Path('/etc/lss-inference-supervisor/credentials'))\n"
        "r=str(uuid4()); lease=c.call('acquire',r); assert lease['request_id']==r; c.call('release',r)\n"
    )
    run(["pct", "exec", "630", "--", "python3", "-"], input=program.encode())


def activate():
    run(["pct", "exec", "630", "--", "install", "-d", "-o", "lss-inference-supervisor", "-g", "lss-inference-supervisor",
         "-m", "0700", "/var/lib/lss-inference-supervisor"])
    with locked(Path("/root/lss-on-demand.lock")), admission_lock():
        return _activate()


def _activate():
    if available_kib() < payload["min_available_kib"]:
        raise RuntimeError("Insufficient PVE MemAvailable")
    ensure_idle()
    if not Path(ATTEST).is_file():
        raise RuntimeError("Admission attestation missing; verify coverage first")
    if not ct_exists(MARKER):
        initialize_broker()
        run(["systemctl", "reset-failed", "lss-capacity.service"])
        run(["systemctl", "start", "lss-capacity.service"])
        test_reservation()
        ct_write(MARKER, b"", 0o600)
        ct_system("start", "lss-inference-supervisor.socket")
    verify_ingress()
    print(json.dumps({"activate": "ACTIVE_IDLE"}))


def rollback():
    run(["pct", "exec", "630", "--", "install", "-d", "-o", "lss-inference-supervisor", "-g", "lss-inference-supervisor",
         "-m", "0700", "/var/lib/lss-inference-supervisor"])
    with locked(Path("/root/lss-on-demand.lock")), admission_lock():
        return _rollback()


def _rollback():
    ensure_idle()
    ct_system("disable", "--now", "lss-shared-ingress.service")
    ct_system("disable", "--now", "lss-inference-supervisor.service")
    ct_system("disable", "--now", "lss-inference-supervisor.socket")
    run(["systemctl", "disable", "--now", "lss-capacity.service"])
    if Path(ATTEST).exists():
        Path(ATTEST).unlink()
    saved = json.loads(MANIFEST.read_text())
    for name in (MARKER, DROPIN):
        if ct_exists(name):
            if name in saved:
                restore_ct_file(name)
            else:
                run(["pct", "exec", "630", "--", "rm", "-f", name])
    if RELAY in saved:
        restore_ct_file(RELAY)
    if LLAMA_UNIT in saved:
        restore_ct_file(LLAMA_UNIT)
    ct_system("daemon-reload")
    ct_system("restart", "llama-server.service")
    ct_system("enable", "--now", "lss-qa-inference.socket")
    verify_ingress()
    print(json.dumps({"rollback": "MANUAL_RELAY_RESTORED"}))


initial = root_integrity()
try:
    if MODE == "stage":
        stage()
    elif MODE == "activate":
        activate()
    elif MODE == "rollback":
        rollback()
    else:
        raise SystemExit("Unknown mode")
finally:
    if root_integrity() != initial:
        raise RuntimeError("PVE root credential integrity changed; STOP")
'''

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--stage", action="store_const", dest="mode", const="stage")
    modes.add_argument("--activate", action="store_const", dest="mode", const="activate")
    modes.add_argument("--rollback", action="store_const", dest="mode", const="rollback")
    args = parser.parse_args(argv)
    if not args.mode:
        print(json.dumps(dry_run(), indent=2))
        return 0
    subprocess.run([*SSH, "python3", "-"], input=remote_program(args.mode), text=True, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
