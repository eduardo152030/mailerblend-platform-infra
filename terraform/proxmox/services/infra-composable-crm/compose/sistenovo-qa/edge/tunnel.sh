#!/bin/sh
set -eu
identity=${1:?QA tunnel key}
known=${2:?verified QA relay known_hosts}
exec ssh -N -T -o BatchMode=yes -o StrictHostKeyChecking=yes \
  -o "UserKnownHostsFile=$known" -o IdentitiesOnly=yes -i "$identity" \
  -o ExitOnForwardFailure=yes -o ServerAliveInterval=20 -o ServerAliveCountMax=3 \
  -R 127.0.0.1:18095:127.0.0.1:18095 -R 127.0.0.1:18096:127.0.0.1:18096 \
  qa-tunnel@qa-crm.mailerblend.com
