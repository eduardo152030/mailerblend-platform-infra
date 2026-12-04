#!/usr/bin/env bash
set -euo pipefail
umask 077

mode="${1:?Expected apply, recreate or rollback}"
staged="${2:?Private staging directory required}"
case "$(hostname)" in
  infra-knowledge|infra-diagrams) project="$(hostname)" ;;
  *) exit 2 ;;
esac

root="/opt/$project"
current="$root/edge/nginx.conf"
backup="$staged/$project.nginx.before"
candidate="$staged/nginx.conf"
cd "$root"
compose=(docker compose -p "$project" -f docker-compose.yml -f edge/compose.yml)

validate() {
  "${compose[@]}" run --rm --no-deps gateway nginx -t
}
reload() {
  "${compose[@]}" kill -s HUP gateway
}
health() {
  case "$project" in
    infra-knowledge)
      [[ "$(curl -fsS --max-time 10 --resolve knowledge.test:18443:127.0.0.1 \
        --cacert /opt/infra-knowledge/private/ca.pem https://knowledge.test:18443/_health)" == OK ]]
      ;;
    infra-diagrams)
      local response
      response=$(curl -fsS --max-time 10 http://127.0.0.1:8080/)
      [[ "$response" == *draw.io* || "$response" == *diagrams.net* ]]
      "${compose[@]}" ps --status running gateway | grep -q gateway
      ;;
  esac
}

case "$mode" in
  apply)
    [[ -f "$candidate" ]]
    if cmp -s "$current" "$candidate"; then
      printf '%s\n' 'Sin cambios Nginx'
      exit 0
    fi
    [[ -f "$backup" ]] || cp -p "$current" "$backup"
    cp "$candidate" "$current"
    chmod 644 "$current"
    restore() {
      cp "$backup" "$current"
      chmod 644 "$current"
      validate && reload && health || true
    }
    trap restore ERR
    validate
    reload
    sleep 1
    health
    trap - ERR
    printf '%s\n' 'Nginx actualizado y salud verificada'
    ;;
  recreate)
    [[ -f "$candidate" && -f "$backup" ]]
    cp "$candidate" "$current"
    chmod 644 "$current"
    restore_recreate() {
      cp "$backup" "$current"
      chmod 644 "$current"
      validate && "${compose[@]}" up -d --no-deps gateway && reload && health || true
    }
    trap restore_recreate ERR
    validate
    "${compose[@]}" up -d --no-deps --force-recreate gateway
    sleep 1
    health
    trap - ERR
    printf '%s\n' 'Gateway recreado y salud verificada'
    ;;
  rollback)
    [[ -f "$backup" ]]
    if cmp -s "$current" "$backup"; then
      printf '%s\n' 'Sin cambios Nginx'
      exit 0
    fi
    cp "$backup" "$current"
    chmod 644 "$current"
    validate
    reload
    sleep 1
    health
    printf '%s\n' 'Rollback Nginx y salud verificados'
    ;;
  *) exit 2 ;;
esac
