#!/bin/sh
# Minimal CT637 namespace DAC probe; no container/config/service changes.
set -eu
umask 077
base=/mnt/storage/ct637-userns-probe
[ "$(id -u)" = 0 ]
[ ! -e "$base" ]
install -d -m 0750 -o root -g 100000 "$base"
install -d -m 2770 -o root -g 100000 "$base/setgid-parent"
mkdir "$base/denied-0700"
(umask 0007; mkdir "$base/setgid-parent/allowed-0770")
if lxc-usernsexec -m u:0:100000:65536 -m g:0:100000:65536 -- test -r "$base/denied-0700"; then
  echo 'UNEXPECTED: restrictive control was readable' >&2
  exit 1
fi
lxc-usernsexec -m u:0:100000:65536 -m g:0:100000:65536 -- test -r "$base/setgid-parent/allowed-0770"
lxc-usernsexec -m u:0:100000:65536 -m g:0:100000:65536 -- test -x "$base/setgid-parent/allowed-0770"
stat -c '%u %g %a %n' "$base/denied-0700" "$base/setgid-parent/allowed-0770"
echo 'PASS: inherited 0700 denied; setgid mapped-group 0770 readable/searchable'
