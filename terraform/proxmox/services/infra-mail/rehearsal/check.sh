#!/bin/bash
# Ejecutar exclusivamente en una máquina desechable con systemd.
set -euo pipefail
umask 077
if [[ ${GITHUB_ACTIONS:-} != true || ${RUNNER_ENVIRONMENT:-} != github-hosted || $EUID != 0 ]]; then
    echo 'La prueba instala servicios en una VM desechable de GitHub Actions' >&2
    exit 1
fi
relay=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
fixture=/etc/infra-mail/private
install -m 0700 -d "$fixture"
openssl req -x509 -newkey rsa:2048 -nodes -days 10 -subj /CN=127.0.0.1 \
    -addext subjectAltName=IP:127.0.0.1 -keyout "$fixture/tls.key" -out "$fixture/tls.crt" 2>/dev/null
for identity in crm gotrue crm-migration gotrue-migration other-migration rollback-migration spoof-old spoof-new spoof-named-old spoof-named-new; do
    password=$(openssl rand -hex 20)
    printf '%s' "$password" > "$fixture/$identity.fixture"
    printf '%s:{PLAIN}%s\n' "$identity" "$password" >> "$fixture/service-users"
done
printf '%s\n' 'smtp-sender@example.test crm,gotrue' 'team@nucleotecnologico.es crm-migration,gotrue-migration,rollback-migration' 'other@example.test other-migration,spoof-old,spoof-new,spoof-named-old,spoof-named-new' > "$fixture/sender-login"
install -d /etc/systemd/system/infra-mail-policy.service.d /var/lib/node_exporter/textfile
printf '%s\n' '[Service]' 'Environment=RELAY_RECIPIENTS_PER_MINUTE=1' > /etc/systemd/system/infra-mail-policy.service.d/quota.conf
"$relay/install-mailpit.sh"
"$relay/install-relay.sh" --mailpit
python3 "$relay/rehearsal/check.py"

# La prueba del remitente usa solo Mailpit y credenciales sintéticas de esta VM.
postconf -X sender_canonical_maps sender_canonical_classes
postconf -PX submission/inet/smtpd_milters submission/inet/milter_default_action
postfix reload
unshare --uts bash -eu -c '
    hostname infra-mail
    activation=$1/activate-sender-translation.sh
    output=$("$activation")
    printf "%s\n" "$output"
    backup=$(sed -n "s/^Copia para reversión: //p" <<< "$output")
    test -n "$backup"
    test "$("$activation")" = "Traducción vigente. Sin recarga."
    python3 "$1/rehearsal/check-sender-translation.py" active
    original_size=$(stat -c %s /etc/postfix/main.cf)
    printf "\n# Ensayo de cambio posterior\n" >> /etc/postfix/main.cf
    drift=$(sha256sum /etc/postfix/main.cf)
    if "$activation" --rollback "$backup"; then
        echo "La reversión aceptó cambios posteriores" >&2
        exit 1
    fi
    test "$(sha256sum /etc/postfix/main.cf)" = "$drift"
    truncate -s "$original_size" /etc/postfix/main.cf
    "$activation" --rollback "$backup"
    python3 "$1/rehearsal/check-sender-translation.py" rolled-back
' _ "$relay"
