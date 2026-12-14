#!/bin/bash
# Ensaya el bloque remoto sin SSH, PVE ni escrituras fuera del directorio temporal.
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
cp ../../services/infra-llm/systemd/llama-server.service "$tmp/"
sed -n '/^if ct test -f \/etc\/llama\/models.ini/,$p' deploy-e4b.sh | sed "$ s/'$//" > "$tmp/run"
cd "$tmp"
ct() {
  case "$1 $2" in
    "test -f") return 0 ;;
    "cat /etc/llama/models.ini") echo preset ;;
    "cat /etc/systemd/system/llama-server.service")
      if test "$scenario" = drift; then echo drift; else cat llama-server.service; fi ;;
    "systemctl is-active") return 3 ;;
    "systemctl is-enabled") test "$scenario" != disabled ;;
    "cp -an") return 0 ;;
    *) echo "$*" >>mutations; return 1 ;;
  esac
}
python3() { echo HALT >>calls; return 1; }
for scenario in drift disabled halt; do
  : >calls
  if (set -eu; source run); then exit 1; fi
  test ! -s mutations
  if test "$scenario" = halt; then grep -qx HALT calls; else test ! -s calls; fi
done
