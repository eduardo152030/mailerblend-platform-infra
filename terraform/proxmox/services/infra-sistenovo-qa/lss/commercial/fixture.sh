#!/bin/bash
set -euo pipefail
test "$(hostname)" = infra-sistenovo-qa
case "$1" in
  off) sql='DELETE FROM lss416_fixture' ;;
  negative) sql="DELETE FROM lss416_fixture; INSERT INTO lss416_fixture VALUES ('GUARDIAN',NULL,now()+interval '15 minutes')" ;;
  positive) sql="DELETE FROM lss416_fixture; INSERT INTO lss416_fixture VALUES ('GUARDIAN',now(),now()+interval '15 minutes')" ;;
  *) exit 2 ;;
esac
docker exec -i lss-integrated-qa-crm-postgres-1 psql -X -v ON_ERROR_STOP=1 -U postgres -d lss_crm_qa -c "BEGIN; $sql; COMMIT;"
