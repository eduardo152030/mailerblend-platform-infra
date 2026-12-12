#!/usr/bin/env bash
# Reconcile the inventory profile via the existing verified guest SSH identity.
set -euo pipefail

mode=${1:-}
here=$(cd "$(dirname "$0")/.." && pwd)
if [[ "$mode" == --render ]]; then
    [[ $# == 3 && "$2" =~ ^(compact|standard|existing-eva)$ && "$3" =~ ^(true|false)$ ]]
    profile=$2
    docker=$3
else
    if [[ "$mode" == --local ]]; then
        [[ $# == 3 && "$2" =~ ^--(check|apply)$ && "$3" =~ ^[[:alnum:]][[:alnum:]_.-]*$ ]]
    else
        [[ $# == 3 && "$mode" =~ ^--(check|apply)$ && "$2" =~ ^[[:alnum:]_][[:alnum:]_.@-]*$ &&
       "$3" =~ ^[[:alnum:]][[:alnum:]_.-]*$ ]] || {
            echo 'Usage: install-ct-disk-hygiene.sh --check|--apply SSH_DEST INVENTORY_SERVICE' >&2
            exit 2
        }
    fi
    read -r profile docker < <(python3 -c 'import json, sys
entry = json.load(open(sys.argv[1]))["services"][sys.argv[2]]
print(entry["profile"], str(entry["docker"]).lower())' "$here/inventory/disk-hygiene.json" "$3")
fi
templates="$here/templates/provisioning/disk-hygiene"
render_guest() {
    read -r journal_size runtime_size cache_size < <(python3 -c 'import json, sys
p = json.load(open(sys.argv[1]))["profiles"][sys.argv[2]]
print(p["journal"] or "preserve", p["runtime"] or "preserve", p["build_cache"])' "$here/inventory/disk-hygiene.json" "$profile")
    journal=$(sed -e "s/^SystemMaxUse=.*/SystemMaxUse=$journal_size/" -e "s/^RuntimeMaxUse=.*/RuntimeMaxUse=$runtime_size/" "$templates/70-iac-disk.conf")
    printf 'journal=%q\ntmpfiles=%q\nprofile=%q\ndocker=%q\ncache_size=%q\n' \
        "$journal" "$(cat "$templates/iac-build-tmp.conf")" "$profile" "$docker" "$cache_size"
    cat <<'GUEST'
set -euo pipefail
[[ "$(hostname)" == "$2" && "$(systemd-detect-virt --container)" == lxc ]]
systemctl is-active --quiet systemd-journald.service
journal_path=/etc/systemd/journald.conf.d/70-iac-disk.conf
tmpfiles_path=/etc/tmpfiles.d/iac-build-tmp.conf
if [[ "$1" == --apply ]]; then
    [[ "$EUID" == 0 ]]
    scratch=$(mktemp -d)
    trap 'rm -rf -- "$scratch"' EXIT
    printf '%s\n' "$journal" > "$scratch/journal"
    printf '%s\n' "$tmpfiles" > "$scratch/tmpfiles"
    install -d -m 0755 /etc/systemd/journald.conf.d /etc/tmpfiles.d
    changed=false
    if [[ "$profile" != existing-eva ]] && ! cmp -s "$scratch/journal" "$journal_path"; then
        install -m 0644 "$scratch/journal" "$journal_path"
        changed=true
    fi
    if ! cmp -s "$scratch/tmpfiles" "$tmpfiles_path"; then
        install -m 0644 "$scratch/tmpfiles" "$tmpfiles_path"
    fi
    systemd-tmpfiles --create "$tmpfiles_path"
    if ! systemctl is-active --quiet systemd-tmpfiles-clean.timer; then
        systemctl enable --now systemd-tmpfiles-clean.timer
    fi
    if $changed; then
        systemctl restart systemd-journald.service
    fi
fi
if [[ "$profile" != existing-eva ]]; then
    diff -u <(printf '%s\n' "$journal") "$journal_path"
fi
diff -u <(printf '%s\n' "$tmpfiles") "$tmpfiles_path"
systemctl is-active --quiet systemd-journald.service
systemctl is-active --quiet systemd-tmpfiles-clean.timer
test -d /tmp/iac-build
# Docker daemon defaults take effect at the service's next approved restart.
# Existing container log settings change when their own Compose rollout recreates them.
if $docker; then
    python3 - "$1" "$cache_size" <<'DOCKER'
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

mode, budget = sys.argv[1:]
path = Path("/etc/docker/daemon.json")
if path.is_symlink():
    raise SystemExit("Docker config is a symlink; reconcile in its owning IaC")
before = json.loads(path.read_text()) if path.exists() else {}
desired = json.loads(json.dumps(before))
if "log-driver" not in desired or desired["log-driver"] in ("json-file", "local"):
    desired.setdefault("log-driver", "local")
    desired.setdefault("log-opts", {}).update({"max-size": "10m", "max-file": "3"})
else:
    raise SystemExit("Custom Docker logging driver requires a versioned per-service policy")
gc = desired.setdefault("builder", {}).setdefault("gc", {})
if gc.get("policy"):
    raise SystemExit("Custom BuildKit GC requires a versioned per-service policy")
gc.update({"enabled": True, "defaultKeepStorage": budget})
if desired != before:
    if mode == "--check":
        raise SystemExit("Docker defaults pending reconciliation")
    path.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        json.dump(desired, out, indent=2)
    temporary = Path(out.name)
    try:
        if shutil.which("dockerd"):
            subprocess.run(["dockerd", "--validate", "--config-file", str(temporary)], check=True)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    print("Docker defaults staged for the next authorized restart")
DOCKER
    if command -v docker >/dev/null; then
        docker info --format 'DockerRootDir={{.DockerRootDir}} LoggingDriver={{.LoggingDriver}}' || test "$1" = --apply
    else
        echo 'Docker defaults staged, Docker installation pending'
    fi
fi
journalctl --disk-usage
df -h / /tmp
GUEST
}
if [[ "$mode" == --render ]]; then
    render_guest
elif [[ "$mode" == --local ]]; then
    render_guest | bash -s -- "$2" "$3"
else
    render_guest | ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$HOME/.ssh/known_hosts" \
        -o BatchMode=yes -- "$2" bash -s -- "$1" "$3"
fi
