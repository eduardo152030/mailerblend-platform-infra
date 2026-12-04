#!/bin/sh
# Fresh LSS-only database initialization. Never mount on sistenovo-crm-qa.
set -eu
test "$POSTGRES_DB" = lss_crm_qa
test "$POSTGRES_USER" = postgres
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -v auth_password="$LSS_AUTH_DB_PASSWORD" -v crm_password="$LSS_CRM_DB_PASSWORD" <<'SQL'
CREATE ROLE lss_auth LOGIN NOINHERIT PASSWORD :'auth_password';
CREATE ROLE lss_crm LOGIN NOINHERIT PASSWORD :'crm_password';
CREATE SCHEMA auth AUTHORIZATION lss_auth;
ALTER ROLE lss_auth IN DATABASE lss_crm_qa SET search_path TO auth;
SQL
printf '%s\n' 'Initialized LSS roles only; apply reviewed CRM migrations separately.'
