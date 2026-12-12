#!/usr/bin/env bash
# Authorized maintenance of the shared Docker Engine on CT637 only.
set -euo pipefail

[[ "$(hostname)" == infra-sistenovo-qa && "$(systemd-detect-virt --container)" == lxc ]]
[[ -z "${DOCKER_HOST:-}${DOCKER_CONTEXT:-}" ]]
root=$(cd "$(dirname "$0")" && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

if [[ "${1:-}" == probe-builder ]]; then
    # Exercise the embedded BuildKit with two identical tiny builds and one fixed probe tag.
    mkdir "$tmp/context"
    printf 'FROM scratch\nCOPY proof /proof\n' > "$tmp/context/Dockerfile"
    printf 'CT637 native builder probe\n' > "$tmp/context/proof"
    tar -C "$tmp/context" -cf "$tmp/context.tar" Dockerfile proof
    for attempt in 1 2; do
        if ! curl --fail-with-body --silent --show-error --max-time 60 --unix-socket /var/run/docker.sock \
            -H 'Content-Type: application/x-tar' --data-binary "@$tmp/context.tar" \
            'http://localhost/build?version=2&t=mailerblend-ct637-builder-probe%3Astable' > "$tmp/build-$attempt.json"; then
            cat "$tmp/build-$attempt.json" >&2
            exit 1
        fi
        python3 - "$tmp/build-$attempt.json" "$attempt" <<'PY'
import json
from pathlib import Path
import sys
rows = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
if not rows or any(row.get("error") or row.get("errorDetail") for row in rows):
    raise SystemExit(rows)
print(f"Embedded BuildKit build {sys.argv[2]}: PASS")
for row in rows:
    stream = row.get("stream", "").strip()
    if "CACHED" in stream:
        print(stream)
PY
        docker system df
    done
    exit 0
fi

if [[ "${1:-}" == recover-lss-router ]]; then
    [[ "${2:-}" =~ ^[0-9a-f]{64}$ ]]
    [[ "$(docker inspect -f '{{.Name}}' "$2")" == /lss-integrated-qa-router-1 ]]
    [[ "$(docker inspect -f '{{.State.Health.Status}}' lss-integrated-qa-crm-api-1)" == healthy ]]
    if [[ "$(docker inspect -f '{{.State.Running}}' "$2")" != true ]]; then
        docker start "$2"
    fi
    [[ "$(docker inspect -f '{{.State.Running}}' "$2")" == true ]]
    exit 0
fi

[[ "${1:-}" == restart && "${2:-}" == --authorized-ct637 ]]
systemctl is-active --quiet docker
dockerd --validate --config-file /etc/docker/daemon.json
docker ps --no-trunc --format '{{.ID}}' | sort > "$tmp/running"
docker ps -a --no-trunc --format '{{.ID}}' | sort > "$tmp/all"
docker volume ls --format '{{.Name}}' | sort > "$tmp/volumes"
mapfile -t ids < "$tmp/running"
[[ "${#ids[@]}" == 30 ]]
docker inspect --format '{{.Name}} {{.HostConfig.RestartPolicy.Name}} {{.State.Status}} {{.Image}}' "${ids[@]}"
bash "$root/health.sh"
systemctl restart docker
systemctl is-active --quiet docker
# Keep stopped fixtures stopped. Recover prerequisites before the rest.
for kind in storage apps ingress; do
    for id in "${ids[@]}"; do
        name=$(docker inspect -f '{{.Name}}' "$id")
        case "$name" in
            *postgres*|*redis*) group=storage ;;
            *router*|*proxy*|*tls-upstream*) group=ingress ;;
            *) group=apps ;;
        esac
        if [[ "$group" == "$kind" && "$(docker inspect -f '{{.State.Running}}' "$id")" != true ]]; then
            docker start "$id"
        fi
    done
    if [[ "$kind" == storage ]]; then
        for attempt in {1..30}; do
            unready=$(docker inspect -f '{{.Name}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "${ids[@]}" \
                | awk '$1 ~ /postgres|redis/ && $2 != "" && $2 != "healthy"')
            [[ -z "$unready" ]] && break
            sleep 2
        done
    fi
done
docker ps --no-trunc --format '{{.ID}}' | sort | diff -u "$tmp/running" -
docker ps -a --no-trunc --format '{{.ID}}' | sort | diff -u "$tmp/all" -
docker volume ls --format '{{.Name}}' | sort | diff -u "$tmp/volumes" -
for attempt in {1..24}; do
    if bash "$root/health.sh"; then break; fi
    sleep 5
done
bash "$root/health.sh"
docker info --format 'Root={{.DockerRootDir}} LiveRestore={{.LiveRestoreEnabled}} Log={{.LoggingDriver}}'
