#!/bin/sh
set -eu
password=$(cat /run/secrets/auth_db_password)
case "$password" in *[!a-f0-9]*|'') exit 1;; esac
test "${#password}" -ge 48
GOTRUE_DB_DATABASE_URL="postgres://crm_auth:$password@postgres:5432/postgres?sslmode=disable&search_path=auth"
GOTRUE_JWT_SECRET=$(cat /run/secrets/jwt_secret)
test "${#GOTRUE_JWT_SECRET}" -ge 64
export GOTRUE_DB_DATABASE_URL GOTRUE_JWT_SECRET
exec /usr/local/bin/auth
