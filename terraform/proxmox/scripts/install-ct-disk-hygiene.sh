#!/usr/bin/env bash
# Apply the compact disk profile via the existing verified guest SSH identity.
set -euo pipefail

[[ $# == 3 && "$1" =~ ^--(check|apply)$ && "$2" =~ ^[[:alnum:]_][[:alnum:]_.@-]*$ &&
   "$3" =~ ^[[:alnum:]][[:alnum:]_.-]*$ ]] || {
    echo 'Usage: install-ct-disk-hygiene.sh --check|--apply SSH_DEST EXPECTED_HOSTNAME' >&2
    exit 2
}
templates=$(cd "$(dirname "$0")/../templates/provisioning/disk-hygiene" && pwd)
{
    printf 'journal=%q\ntmpfiles=%q\n' "$(cat "$templates/70-iac-disk.conf")" "$(cat "$templates/iac-build-tmp.conf")"
    cat <<'GUEST'
set -euo pipefail
[[ "$(hostname)" == "$2" && "$(systemd-detect-virt --container)" == lxc ]]
systemctl is-active --quiet systemd-journald.service
systemctl is-active --quiet systemd-tmpfiles-clean.timer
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
    if ! cmp -s "$scratch/journal" "$journal_path"; then
        install -m 0644 "$scratch/journal" "$journal_path"
        changed=true
    fi
    if ! cmp -s "$scratch/tmpfiles" "$tmpfiles_path"; then
        install -m 0644 "$scratch/tmpfiles" "$tmpfiles_path"
    fi
    systemd-tmpfiles --create "$tmpfiles_path"
    if $changed; then
        systemctl restart systemd-journald.service
    fi
fi
diff -u <(printf '%s\n' "$journal") "$journal_path"
diff -u <(printf '%s\n' "$tmpfiles") "$tmpfiles_path"
systemctl is-active --quiet systemd-journald.service
systemctl is-active --quiet systemd-tmpfiles-clean.timer
test -d /tmp/iac-build
journalctl --disk-usage
df -h / /tmp
GUEST
} | ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$HOME/.ssh/known_hosts" \
    -o BatchMode=yes -- "$2" bash -s -- "$1" "$3"
