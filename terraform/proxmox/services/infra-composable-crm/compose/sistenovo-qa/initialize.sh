#!/bin/sh
set -eu
test "$POSTGRES_DB" = sistenovo_qa
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -v auth_password="$QA_AUTH_DB_PASSWORD" -v crm_password="$QA_APP_DB_PASSWORD" <<'SQL'
CREATE ROLE crm_auth LOGIN NOINHERIT PASSWORD :'auth_password';
CREATE ROLE crm_qa LOGIN NOINHERIT PASSWORD :'crm_password';
CREATE SCHEMA auth AUTHORIZATION crm_auth;
ALTER ROLE crm_auth IN DATABASE sistenovo_qa SET search_path TO auth;
SQL
for migration in 00_crm_schema_v2_robusto.sql 01_patch_contacto_nombre_denorm.sql \
  04_add_updated_at_pendientes.sql 05_add_updated_at_presupuestos.sql 05_add_urgencia.sql \
  06_add_proveedores.sql 07_add_gastos_basico_es.sql 08_add_gastos_triggers.sql \
  09_add_gastos_project_key.sql 14_contact_notifications.sql 15_qa_webform_cloud_label.sql 16_qa_workspace_read_schema.sql; do
    psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "/schema/$migration"
done
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
GRANT USAGE ON SCHEMA public, crm_notifications TO crm_qa;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public, crm_notifications TO crm_qa;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public, crm_notifications TO crm_qa;
UPDATE crm_notifications.preferences SET enabled=true, recipients=ARRAY['sales-qa@example.com'] WHERE id;
SQL
