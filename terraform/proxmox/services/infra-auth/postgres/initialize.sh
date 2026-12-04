#!/bin/sh
set -eu
export AUTH_DB_PASSWORD
AUTH_DB_PASSWORD=$(cat /run/secrets/auth_db_password)
psql -X --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv auth_password AUTH_DB_PASSWORD
CREATE ROLE crm_auth LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'auth_password';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA auth AUTHORIZATION crm_auth;
ALTER ROLE crm_auth IN DATABASE postgres SET search_path TO auth;
SQL
