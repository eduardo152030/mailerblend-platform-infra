#!/bin/sh
set -eu
GOTRUE_SMTP_PASS=$(cat /run/secrets/smtp_password)
test -n "$GOTRUE_SMTP_PASS"
export GOTRUE_SMTP_PASS
exec /bin/sh /opt/infra-auth/start-auth.sh
