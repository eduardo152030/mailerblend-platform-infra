#!/usr/bin/env bash
set -euo pipefail
[[ ${LSS_NFT_ISOLATED_TEST:-} == 1 && $(id -u) == 0 ]] || { echo 'requires unshare user/net/mount and guard'; exit 2; }
ROOT=$(git rev-parse --show-toplevel)/terraform/proxmox
RULES="$ROOT/services/infra-excraper/security/enrichment.nft"
SERVER="$ROOT/tests/crm/tcp_test_server.py"
if [[ "${IAC_TMP_ACTIVE:-}" != 1 ]]; then
  exec "$(dirname "$0")/../../scripts/with-iac-tmp" bash "$0" "$@"
fi
TMP=$(mktemp -d "${TMPDIR:-/tmp}/lss-nft-test-XXXXXX")
PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do kill "$pid" 2>/dev/null || true; done
  ip netns del lss_client 2>/dev/null || true
  ip netns del lss_server 2>/dev/null || true
  rm -rf "$TMP"
}
trap cleanup EXIT
mount -t tmpfs tmpfs /run
mkdir -p /run/netns
ip netns add lss_client
ip netns add lss_server
ip link set lo up
ip link add vh type veth peer name vc
ip link set vc netns lss_client
ip addr add 192.168.1.120/24 dev vh
ip link set vh up
ip netns exec lss_client ip link set lo up
ip netns exec lss_client ip addr add 192.168.1.119/24 dev vc
ip netns exec lss_client ip link set vc up
ip netns exec lss_client ip route add default via 192.168.1.120
# Forwarded namespace simulates Docker's routed container path (not Docker NAT itself).
ip link add vfh type veth peer name vfs
ip link set vfs netns lss_server
ip addr add 10.20.0.1/24 dev vfh
ip link set vfh up
sysctl -qw net.ipv4.ip_forward=1
ip netns exec lss_server ip link set lo up
ip netns exec lss_server ip addr add 10.20.0.2/24 dev vfs
ip netns exec lss_server ip link set vfs up
ip netns exec lss_server ip route add default via 10.20.0.1
ip netns exec lss_client ip route add 10.20.0.0/24 via 192.168.1.120
start_server() { python3 "$SERVER" "$1" & PIDS+=("$!"); }
start_ns_server() { ip netns exec lss_server python3 "$SERVER" "$1" & PIDS+=("$!"); }
start_server 3001; start_server 3000; start_server 22; start_server 9100; start_ns_server 3001
sleep 0.3
set_client() {
  ip netns exec lss_client ip addr flush dev vc
  ip netns exec lss_client ip addr add "$1/24" dev vc
  ip netns exec lss_client ip route replace default via 192.168.1.120
  ip netns exec lss_client ip route replace 10.20.0.0/24 via 192.168.1.120
}
connect() { ip netns exec lss_client python3 -c 'import socket,sys; s=socket.create_connection((sys.argv[1],int(sys.argv[2])),timeout=.6); assert s.recv(2)==b"ok"; s.close()' "$1" "$2" 2>/dev/null; }
expect_ok() { connect "$2" "$3"; echo "$1=PASS"; }
expect_drop() { if connect "$2" "$3"; then echo "$1=FAIL"; exit 1; else echo "$1=PASS"; fi; }
nft -c -f "$RULES"
nft -f "$RULES"
nft list ruleset > "$TMP/first"
nft -f "$RULES"
nft list ruleset > "$TMP/second"
cmp "$TMP/first" "$TMP/second"
echo 'syntax_load_reapply_idempotency=PASS'
expect_ok input_allowed 192.168.1.120 3001
expect_ok established_response 192.168.1.120 3001
expect_ok forward_allowed 10.20.0.2 3001
set_client 192.168.1.130
expect_drop input_denied 192.168.1.120 3001
expect_drop forward_denied 10.20.0.2 3001
expect_ok ssh_unaffected 192.168.1.120 22
expect_ok monitoring_unaffected 192.168.1.120 9100
set_client 192.168.1.119
expect_drop legacy_browser_denied 192.168.1.120 3000
nft delete table inet lss_enrichment
set_client 192.168.1.130
expect_ok rollback_input_restored 192.168.1.120 3001
expect_ok rollback_forward_restored 10.20.0.2 3001
expect_ok rollback_legacy_restored 192.168.1.120 3000
echo 'rollback=PASS'
echo 'docker_nat_runtime=NOT_TESTED'
echo 'ipv6_runtime=NOT_TESTED_COMPOSE_IPV4_BIND_ONLY'
