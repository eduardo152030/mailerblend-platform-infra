#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

[[ ! -L "$1" && "$(stat -c '%u:%g:%a:%F' -- "$1")" == '0:0:600:regular file' ]]
# Accept only this key and a nonempty Base64 value. Report no secret material.
awk '
  NR == 1 && /^CONTAINER_CONFIG=[A-Za-z0-9+\/]+=?=?$/ &&
    $0 !~ /REPLACE_WITH/ { valid=1 }
  END { exit !(NR == 1 && valid) }
' "$1"
