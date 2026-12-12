#!/usr/bin/env bash
# Authorized maintenance of the shared Docker Engine on CT637 only.
set -euo pipefail

[[ "$(hostname)" == infra-sistenovo-qa && "$(systemd-detect-virt --container)" == lxc ]]
[[ -z "${DOCKER_HOST:-}${DOCKER_CONTEXT:-}" ]]
root=$(cd "$(dirname "$0")" && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

embedded_build() {
    local context=$1 tag=$2
    shift 2
    if ! tar -C "$context" -cf - . |
        curl --fail-with-body --silent --show-error --max-time 900 --unix-socket /var/run/docker.sock \
            -H 'Content-Type: application/x-tar' --data-binary @- --url-query version=2 \
            --url-query "t=$tag" "$@" http://localhost/build > "$tmp/build.json"; then
        cat "$tmp/build.json" >&2
        return 1
    fi
    python3 - "$tmp/build.json" <<'PY'
import json
from pathlib import Path
import sys
rows = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
if not rows or any(row.get("error") or row.get("errorDetail") for row in rows):
    raise SystemExit(rows)
print("Embedded BuildKit: PASS")
PY
    docker image inspect -f 'IMAGE_ID={{.Id}}' "$tag"
}

if [[ "${1:-}" == build ]]; then
    [[ "${2:-}" =~ ^eva-agent-notifications:qa-[0-9a-f]{40}$ ]]
    if image=$(docker image inspect -f '{{.Id}} {{index .Config.Labels "com.mailerblend.lifecycle"}}' "$2" 2>/dev/null); then
        [[ "${image#* }" == agent-notifications-qa ]] || { echo 'Existing release image ownership differs' >&2; exit 1; }
        printf 'Existing release image reused: %s\n' "${image%% *}"
        exit 0
    fi
    context="$root/../../infra-eva-assistant-bot/compose/api"
    # This is an immutable archive of the tracked QA build context.
    [[ ! -e "$context/.dockerignore" ]] || { echo 'Build context exclusion requires review' >&2; exit 1; }
    embedded_build "$context" "$2" --url-query 'labels={"com.mailerblend.lifecycle":"agent-notifications-qa"}'
    exit 0
fi

if [[ "${1:-}" == probe-builder ]]; then
    # Exercise the embedded BuildKit with two identical tiny builds and one fixed probe tag.
    mkdir "$tmp/context"
    printf 'FROM scratch\nCOPY proof /proof\n' > "$tmp/context/Dockerfile"
    printf 'CT637 native builder probe\n' > "$tmp/context/proof"
    for attempt in 1 2; do
        embedded_build "$tmp/context" mailerblend-ct637-builder-probe:stable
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
