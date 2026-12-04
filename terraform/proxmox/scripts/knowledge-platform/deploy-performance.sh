#!/usr/bin/env bash
set -euo pipefail
umask 077

action="${1:?Expected gateway, recreate, rollback, probe or rollback-probe}"
target="${2:?Expected infra-knowledge, infra-diagrams or infra-modeling}"
case "$target" in
  infra-knowledge) ct=633 ;;
  infra-diagrams) ct=634 ;;
  infra-modeling) ct=635 ;;
  *) exit 2 ;;
esac
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
remote=/root/knowledge-performance
ct_stage=/root/knowledge-performance
ssh=(ssh -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o StrictHostKeyChecking=yes
     -o BatchMode=yes -o ConnectTimeout=10 pve)
scp=(scp -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o StrictHostKeyChecking=yes
     -o BatchMode=yes -o ConnectTimeout=10)

copy_in() {
  local source="$1" relative="$2" name
  name=$(basename "$source")
  "${ssh[@]}" "install -d -m 700 '$remote/$relative'"
  "${scp[@]}" "$source" "pve:$remote/$relative/$name"
  "${ssh[@]}" "pct exec $ct -- install -d -m 700 '$ct_stage/$relative'"
  "${ssh[@]}" "pct push $ct '$remote/$relative/$name' '$ct_stage/$relative/$name'"
}

verify_gzip() {
  [[ "$target" == infra-diagrams ]] || return 0
  "${ssh[@]}" "pct exec 109 -- python3 -c 'import subprocess,sys
p=subprocess.run([\"curl\",\"-fsS\",\"--raw\",\"--max-time\",\"30\",\"--cacert\",\"/etc/nginx/knowledge-platform/ct634-ca.pem\",\"--resolve\",\"drawio.internal:18444:192.168.1.63\",\"-H\",\"Accept-Encoding: gzip\",\"-D\",\"-\",\"https://drawio.internal:18444/js/app.min.js\"],capture_output=True)
if p.returncode: sys.exit(p.returncode)
head,body=p.stdout.split(b\"\\r\\n\\r\\n\",1)
ok=b\"content-encoding: gzip\" in head.lower() and len(body)<=3200000
print(\"gzip_verified\",ok,\"bytes\",len(body))
sys.exit(0 if ok else 1)'"
}

case "$action" in
  gateway)
    [[ "$ct" != 635 ]]
    copy_in "$root/scripts/knowledge-platform/apply-nginx-performance.sh" .
    copy_in "$root/services/$target/edge/nginx.conf" .
    "${ssh[@]}" "pct exec $ct -- bash '$ct_stage/apply-nginx-performance.sh' apply '$ct_stage'"
    if ! verify_gzip; then
      "${ssh[@]}" "pct exec $ct -- bash '$ct_stage/apply-nginx-performance.sh' rollback '$ct_stage'"
      exit 1
    fi
    ;;
  recreate)
    [[ "$ct" == 634 ]]
    copy_in "$root/scripts/knowledge-platform/apply-nginx-performance.sh" .
    copy_in "$root/services/$target/edge/nginx.conf" .
    "${ssh[@]}" "pct exec $ct -- bash '$ct_stage/apply-nginx-performance.sh' recreate '$ct_stage'"
    if ! verify_gzip; then
      "${ssh[@]}" "pct exec $ct -- bash '$ct_stage/apply-nginx-performance.sh' rollback '$ct_stage'"
      exit 1
    fi
    ;;
  rollback)
    [[ "$ct" != 635 ]]
    copy_in "$root/scripts/knowledge-platform/apply-nginx-performance.sh" .
    "${ssh[@]}" "pct exec $ct -- bash '$ct_stage/apply-nginx-performance.sh' rollback '$ct_stage'"
    ;;
  probe)
    backup="$ct_stage/probe-backup"
    "${ssh[@]}" "pct exec $ct -- install -d -m 700 '$backup'"
    for file in knowledge-health.sh knowledge-health.service knowledge-health.timer; do
      case "$file" in
        knowledge-health.sh) current=/opt/lxc-monitoring/$file ;;
        *) current=/etc/systemd/system/$file ;;
      esac
      "${ssh[@]}" "pct exec $ct -- sh -c 'if [ -f \"$current\" ] && [ ! -f \"$backup/$file.before\" ]; then cp -p \"$current\" \"$backup/$file.before\"; fi'"
    done
    for file in install.sh probe.sh knowledge-health.service knowledge-health.timer; do
      copy_in "$root/services/common/knowledge-health/$file" probe
    done
    "${ssh[@]}" "pct exec $ct -- bash '$ct_stage/probe/install.sh' '$target'"
    ;;
  rollback-probe)
    backup="$ct_stage/probe-backup"
    for file in knowledge-health.sh knowledge-health.service knowledge-health.timer; do
      case "$file" in
        knowledge-health.sh) current=/opt/lxc-monitoring/$file ;;
        *) current=/etc/systemd/system/$file ;;
      esac
      "${ssh[@]}" "pct exec $ct -- sh -c 'test -f \"$backup/$file.before\" && cp -p \"$backup/$file.before\" \"$current\"'"
    done
    "${ssh[@]}" "pct exec $ct -- systemctl daemon-reload"
    "${ssh[@]}" "pct exec $ct -- /opt/lxc-monitoring/knowledge-health.sh"
    ;;
  *) exit 2 ;;
esac
printf '%s\n' "$action $target: OK"
