#!/bin/bash
set -Eeuo pipefail
umask 077

config=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
postfix_dir=/etc/postfix
map=sender-envelope-translation
policy=/usr/local/lib/infra-mail/submission-policy.py
managed=("$postfix_dir/main.cf" "$postfix_dir/master.cf" "$postfix_dir/$map" "$policy")
lookup="regexp:$postfix_dir/$map"
milter=inet:127.0.0.1:10032
mode=${1:-apply}
case "$mode" in
    apply|--configure) test "$#" -le 1 ;;
    --rollback) test "$#" -eq 2 ;;
    *) echo 'Modo de traducción desconocido' >&2; exit 1 ;;
esac
if [[ "$mode" != --configure ]]; then
    test "$(hostname -s)" = infra-mail
fi
exec 9>"$postfix_dir/.sender-translation.lock"
flock -n 9

save() {
    backup=$(mktemp -d "$postfix_dir/.before-sender-translation.XXXXXXXX")
    for path in "${managed[@]}"; do
        if test -f "$path"; then cp -a "$path" "$backup/"; fi
    done
    printf 'Copia para reversión: %s\n' "$backup"
}

restore() {
    local snapshot=$1
    for path in "${managed[@]}"; do
        if test -f "$snapshot/${path##*/}"; then
            cp -a "$snapshot/${path##*/}" "$path"
        else
            rm -f -- "$path"
        fi
    done
}

policy_ready() {
    /usr/bin/python3 - <<'PY'
import socket
import time

for _ in range(50):
    try:
        for port in (10031, 10032):
            with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                pass
    except OSError:
        time.sleep(0.1)
    else:
        break
else:
    raise SystemExit("Listener local de cuotas o de remitente no disponible")
PY
}

recover() {
    local status=$?
    trap - ERR
    echo "Fallo de activación. Restaurando $backup" >&2
    restore "$backup"
    postfix check
    if [[ "$mode" != --configure ]]; then
        systemctl restart infra-mail-policy
        postfix reload
    fi
    exit "$status"
}

postfix check
if [[ "$mode" == --rollback ]]; then
    [[ "$2" =~ ^/etc/postfix/[.]before-sender-translation[.][a-zA-Z0-9]+$ ]]
    test -d "$2" && test ! -L "$2" && test -f "$2/applied.sha256"
    # No restaurar un snapshot completo sobre cambios posteriores.
    if ! sha256sum --check --status "$2/applied.sha256"; then
        echo 'Se detectaron cambios posteriores. Reversión automática bloqueada.' >&2
        exit 1
    fi
    save
    trap recover ERR
    restart_policy=no
    if ! cmp -s "$2/${policy##*/}" "$policy"; then restart_policy=yes; fi
    restore "$2"
    postfix check
    postfix reload
    if [[ "$restart_policy" == yes ]]; then systemctl restart infra-mail-policy; fi
    systemctl is-active --quiet infra-mail-policy
    trap - ERR
    echo 'Traducción revertida'
    exit
fi

current_map=$(postconf -h sender_canonical_maps)
current_classes=$(postconf -h sender_canonical_classes)
current_milter=$(postconf -P -h submission/inet/smtpd_milters 2>/dev/null || true)
current_action=$(postconf -P -h submission/inet/milter_default_action 2>/dev/null || true)
if [[ "$current_map" == "$lookup" && "$current_classes" == envelope_sender &&
      "$current_milter" == "$milter" && "$current_action" == tempfail ]] &&
    cmp -s "$config/$map" "$postfix_dir/$map" &&
    cmp -s "$config/${policy##*/}" "$policy"; then
    if [[ "$mode" != --configure ]]; then policy_ready; fi
    echo 'Traducción vigente. Sin recarga.'
    exit
fi

[[ -z "$current_map" || "$current_map" == "$lookup" ]]
[[ -z "$current_milter" || "$current_milter" == "$milter" ]]
[[ -z "$current_action" || "$current_action" == tempfail ]]
for parameter in canonical_maps recipient_canonical_maps smtp_generic_maps header_checks smtpd_milters smtpd_milter_maps; do
    test -z "$(postconf -h "$parameter")"
done

test "$(postmap -q 'team@nucleotecnologico.es' "regexp:$config/$map")" = info@sistenovo.es
if ! /usr/bin/python3 -c 'import Milter' 2>/dev/null; then
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --no-upgrade python3-milter
fi
/usr/bin/python3 -c 'import Milter'

save
trap recover ERR
install -m 0644 "$config/$map" "$postfix_dir/"
if ! cmp -s "$config/${policy##*/}" "$policy"; then
    install -m 0644 "$config/${policy##*/}" "$policy"
    if [[ "$mode" != --configure ]]; then systemctl restart infra-mail-policy; fi
fi
if [[ "$mode" != --configure ]]; then policy_ready; fi
postconf -e "sender_canonical_maps = $lookup" 'sender_canonical_classes = envelope_sender'
postconf -P "submission/inet/smtpd_milters=$milter" 'submission/inet/milter_default_action=tempfail'
postfix check
if [[ "$mode" != --configure ]]; then postfix reload; fi
sha256sum "${managed[@]}" > "$backup/applied.sha256"
trap - ERR
echo 'Traducción de remitente configurada'
