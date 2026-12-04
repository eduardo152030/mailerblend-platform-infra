#!/bin/bash
set -Eeuo pipefail
umask 077

config=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
postfix_dir=/etc/postfix
envelope=sender-envelope-translation
header=sender-from-translation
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
    cp -a "$postfix_dir/main.cf" "$backup/"
    for map in "$envelope" "$header"; do
        if test -f "$postfix_dir/$map"; then cp -a "$postfix_dir/$map" "$backup/"; fi
    done
    printf 'Copia para reversión: %s\n' "$backup"
}

restore() {
    local snapshot=$1
    cp -a "$snapshot/main.cf" "$postfix_dir/main.cf"
    for map in "$envelope" "$header"; do
        if test -f "$snapshot/$map"; then
            cp -a "$snapshot/$map" "$postfix_dir/$map"
        else
            rm -f -- "$postfix_dir/$map"
        fi
    done
}

recover() {
    trap - ERR
    restore "$backup"
    postfix check
    if [[ "$mode" != --configure ]]; then postfix reload; fi
    echo 'Configuración anterior restaurada' >&2
    exit 1
}

postfix check
if [[ "$mode" == --rollback ]]; then
    [[ "$2" =~ ^/etc/postfix/[.]before-sender-translation[.][a-zA-Z0-9]+$ ]]
    test -d "$2" && test ! -L "$2" && test -f "$2/main.cf"
    save
    trap recover ERR
    restore "$2"
    postfix check
    postfix reload
    trap - ERR
    echo 'Traducción revertida'
    exit
fi

envelope_lookup="regexp:$postfix_dir/$envelope"
header_lookup="regexp:$postfix_dir/$header"
current_envelope=$(postconf -h sender_canonical_maps)
current_header=$(postconf -h header_checks)
current_classes=$(postconf -h sender_canonical_classes)
current_mime=$(postconf -h mime_header_checks)
current_nested=$(postconf -h nested_header_checks)
if [[ "$current_envelope" == "$envelope_lookup" &&
      "$current_header" == "$header_lookup" &&
      "$current_classes" == envelope_sender &&
      -z "$current_mime" && -z "$current_nested" ]] &&
    cmp -s "$config/$envelope" "$postfix_dir/$envelope" &&
    cmp -s "$config/$header" "$postfix_dir/$header"; then
    echo 'Traducción vigente. Sin recarga.'
    exit
fi

# No reemplazar políticas de reescritura o inspección ajenas.
[[ -z "$current_envelope" || "$current_envelope" == "$envelope_lookup" ]]
[[ -z "$current_header" || "$current_header" == "$header_lookup" ]]
[[ -z "$current_mime" || "$current_mime" == '$header_checks' ]]
[[ -z "$current_nested" || "$current_nested" == '$header_checks' ]]
for parameter in canonical_maps recipient_canonical_maps smtp_generic_maps; do
    test -z "$(postconf -h "$parameter")"
done

test "$(postmap -q 'team@nucleotecnologico.es' "regexp:$config/$envelope")" = info@sistenovo.es
test "$(postmap -q 'From: CRM <team@nucleotecnologico.es>' "regexp:$config/$header")" = 'REPLACE From: CRM <info@sistenovo.es>'

save
trap recover ERR
install -m 0644 "$config/$envelope" "$config/$header" "$postfix_dir/"
# MIME and nested headers have their own tables, so attached messages are untouched.
postconf -e "sender_canonical_maps = $envelope_lookup" 'sender_canonical_classes = envelope_sender' \
    "header_checks = $header_lookup" 'mime_header_checks =' 'nested_header_checks ='
postfix check
if [[ "$mode" != --configure ]]; then postfix reload; fi
trap - ERR
echo 'Traducción de remitente configurada'
