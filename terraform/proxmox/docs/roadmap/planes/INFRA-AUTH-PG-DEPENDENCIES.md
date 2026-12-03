# Inventario PostgreSQL de identidad · CT618

3 de diciembre de 2026. Evidencia de catálogo viva. [Método y ADR](INFRA-AUTH-ADR-PROPOSAL.md).
FK = clave foránea. Bytes de tabla incluyen índices y TOAST.
Las filas representan objetos o conjuntos homogéneos confirmados por nombre de catálogo.

| Objeto | Tipo | Origen → destino | Clase | Propósito / evidencia | Impacto y tratamiento | Issue | Estado |
|---|---|---|---|---|---|---|---|
| `refresh_tokens_id_seq` | Secuencia | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Restaurar propiedad y valor de secuencia | #186 | VERIFIED |
| `amr_id_pk` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `audit_log_entries_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 40960 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `audit_logs_instance_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `confirmation_token_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `custom_oauth_providers_created_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `custom_oauth_providers_enabled_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `custom_oauth_providers_identifier_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `custom_oauth_providers_identifier_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `custom_oauth_providers_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `custom_oauth_providers_provider_type_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `email_change_token_current_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `email_change_token_new_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `factor_id_created_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `flow_state_created_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `flow_state_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `identities_email_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `identities_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `identities_provider_id_provider_unique` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `identities_user_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `idx_auth_code` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `idx_oauth_client_states_created_at` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `idx_user_id_auth_method` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `instances_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_amr_claims_session_id_authentication_method_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_challenge_created_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_challenges_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_factors_last_challenged_at_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_factors_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_factors_user_friendly_name_unique` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_factors_user_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_recovery_code_sets_mfa_factor_id_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_recovery_code_sets_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_recovery_code_sets_user_id_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_recovery_codes_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `mfa_recovery_codes_set_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_auth_pending_exp_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_authorizations_authorization_code_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_authorizations_authorization_id_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_authorizations_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_client_states_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_clients_deleted_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_clients_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_consents_active_client_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_consents_active_user_client_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_consents_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_consents_user_client_unique` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `oauth_consents_user_order_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `one_time_tokens_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `one_time_tokens_relates_to_hash_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 32768 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `one_time_tokens_token_hash_hash_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 32768 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `one_time_tokens_user_id_token_type_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `reauthentication_token_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `recovery_token_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `refresh_tokens_instance_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `refresh_tokens_instance_id_user_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `refresh_tokens_parent_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `refresh_tokens_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `refresh_tokens_session_id_revoked_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `refresh_tokens_token_unique` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `refresh_tokens_updated_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `saml_providers_entity_id_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `saml_providers_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `saml_providers_sso_provider_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `saml_relay_states_created_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `saml_relay_states_for_email_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `saml_relay_states_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `saml_relay_states_sso_provider_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `schema_migrations_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `schema_migrations_version_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_tokens_expires_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_tokens_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_tokens_revoked_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_tokens_sso_provider_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_tokens_token_hash_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_created_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_deleted_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_external_id_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_sso_provider_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_updated_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_user_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_user_name_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `scim_users_user_name_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sessions_not_after_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sessions_oauth_client_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sessions_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sessions_user_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sso_domains_domain_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sso_domains_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sso_domains_sso_provider_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sso_providers_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sso_providers_resource_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `sso_providers_resource_id_pattern_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `unique_phone_factor_per_user` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `user_id_created_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `users_email_partial_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `users_instance_id_email_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `users_instance_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `users_is_anonymous_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `users_phone_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `users_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 16384 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `webauthn_challenges_expires_at_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `webauthn_challenges_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `webauthn_challenges_user_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `webauthn_credentials_credential_id_key` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `webauthn_credentials_pkey` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `webauthn_credentials_user_id_idx` | Índice | auth → auth | AUTH_ONLY | pg_class; 8192 bytes | Recrear desde post-data y comprobar validez | #186 | VERIFIED |
| `audit_log_entries` | Tabla | auth → auth | AUTH_ONLY | pg_class; 245760 bytes; 604 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `custom_oauth_providers` | Tabla | auth → auth | AUTH_ONLY | pg_class; 57344 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `flow_state` | Tabla | auth → auth | AUTH_ONLY | pg_class; 40960 bytes; 0 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `identities` | Tabla | auth → auth | AUTH_ONLY | pg_class; 81920 bytes; 1 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `instances` | Tabla | auth → auth | AUTH_ONLY | pg_class; 16384 bytes; 0 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `mfa_amr_claims` | Tabla | auth → auth | AUTH_ONLY | pg_class; 65536 bytes; 7 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `mfa_challenges` | Tabla | auth → auth | AUTH_ONLY | pg_class; 24576 bytes; 0 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `mfa_factors` | Tabla | auth → auth | AUTH_ONLY | pg_class; 57344 bytes; 0 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `mfa_recovery_code_sets` | Tabla | auth → auth | AUTH_ONLY | pg_class; 24576 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `mfa_recovery_codes` | Tabla | auth → auth | AUTH_ONLY | pg_class; 24576 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `oauth_authorizations` | Tabla | auth → auth | AUTH_ONLY | pg_class; 40960 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `oauth_client_states` | Tabla | auth → auth | AUTH_ONLY | pg_class; 24576 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `oauth_clients` | Tabla | auth → auth | AUTH_ONLY | pg_class; 24576 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `oauth_consents` | Tabla | auth → auth | AUTH_ONLY | pg_class; 49152 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `one_time_tokens` | Tabla | auth → auth | AUTH_ONLY | pg_class; 114688 bytes; 1 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `refresh_tokens` | Tabla | auth → auth | AUTH_ONLY | pg_class; 147456 bytes; 33 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `saml_providers` | Tabla | auth → auth | AUTH_ONLY | pg_class; 32768 bytes; 0 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `saml_relay_states` | Tabla | auth → auth | AUTH_ONLY | pg_class; 40960 bytes; 0 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `schema_migrations` | Tabla | auth → auth | AUTH_ONLY | pg_class; 40960 bytes; 75 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `scim_tokens` | Tabla | auth → auth | AUTH_ONLY | pg_class; 49152 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `scim_users` | Tabla | auth → auth | AUTH_ONLY | pg_class; 90112 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `sessions` | Tabla | auth → auth | AUTH_ONLY | pg_class; 131072 bytes; 7 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `sso_domains` | Tabla | auth → auth | AUTH_ONLY | pg_class; 32768 bytes; 0 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `sso_providers` | Tabla | auth → auth | AUTH_ONLY | pg_class; 32768 bytes; 0 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `users` | Tabla | auth → auth | AUTH_ONLY | pg_class; 163840 bytes; 1 filas; RLS sí | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `webauthn_challenges` | Tabla | auth → auth | AUTH_ONLY | pg_class; 32768 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `webauthn_credentials` | Tabla | auth → auth | AUTH_ONLY | pg_class; 32768 bytes; 0 filas; RLS no | Restaurar tabla, datos, reglas y grants conservando UUID donde corresponda | #186 | VERIFIED |
| `aal_level` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `code_challenge_method` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `factor_status` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `factor_type` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `oauth_authorization_status` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `oauth_client_type` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `oauth_registration_type` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `oauth_response_type` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `one_time_token_type` | Enum | auth → auth | AUTH_ONLY | pg_type, estados de identidad | Restaurar antes de tablas | #186 | VERIFIED |
| `auth.email()` | Función | auth → contexto JWT | AUTH_ONLY | pg_proc; helper JWT | Restaurar y probar con contexto equivalente | #186 | VERIFIED |
| `auth.jwt()` | Función | auth → contexto JWT | AUTH_ONLY | pg_proc; helper JWT | Restaurar y probar con contexto equivalente | #186 | VERIFIED |
| `auth.role()` | Función | auth → contexto JWT | AUTH_ONLY | pg_proc; helper JWT | Restaurar y probar con contexto equivalente | #186 | VERIFIED |
| `auth.uid()` | Función | auth → contexto JWT | AUTH_ONLY | pg_proc; helper JWT | Restaurar y probar con contexto equivalente | #186 | VERIFIED |
| 110 constraints | Constraint | auth → auth | AUTH_ONLY | pg_constraint; 24 FK, 47 CHECK, 27 PK, 12 UNIQUE | Comparar TOC y constraints validadas tras restore | #186 | VERIFIED |
| crm_auth | Rol | Rol → auth | AUTH_ONLY | Propietario y LOGIN, sin acceso funcional a esquemas negocio | Recrear con mínimos privilegios | #186 | VERIFIED |
| postgres | Rol | Rol → base completa | SHARED_ROLE | Rol de administración global, acceso a 27 tablas auth | Separar administración por instancia, no migrar permisos globales de negocio | #185 | VERIFIED |
| pg_trgm, pgcrypto, uuid-ossp, plpgsql | Extensión | public / pg_catalog → base | SHARED_EXTENSION | pg_extension; consumo GoTrue pendiente | Determinar requisito exacto con restore/migraciones | #186 | PARTIALLY VERIFIED |
| CRMAPI | JWT | CRMAPI → contrato GoTrue | APPLICATION_CONTRACT | DSN CRMAPI al mismo postgres y 0 tablas auth seleccionables | Mantener audiencia, issuer, firmante y UUID; probar permisos | #187 | VERIFIED |
| CRM UI, CT109 y SMTP | SDK, proxy y relay | CRM → GoTrue → CT632 | APPLICATION_CONTRACT | Evidencia de #182 y Compose | Conservar cinco rutas, refresh y recuperación | #187 | VERIFIED |
| FK, hooks y RLS | Dependencias | auth ↔ negocio | CROSS_SCHEMA | 0 FK cruzadas, 0 aristas tipadas, 0 triggers seleccionados, 0 políticas con referencia cualificada | Repetir y comparar antes del corte | #186 | VERIFIED |
| Funciones public/crm | Función | negocio → auth | SHARED_FUNCTION | 0 coincidencias cualificadas o request.jwt en búsqueda de pg_proc | Comprobar SQL dinámico y ejecución del CRM en laboratorio | #186 | PARTIALLY VERIFIED |
| Permisos, roles y tablas de negocio | Objetos SQL | CRMAPI → negocio | CRM_ONLY | Rol runtime sin SELECT/USAGE de auth; catálogo muestra cuatro vistas de public | Mantener origen y validar 401/403 y asociaciones | #187 | VERIFIED |
| Usuarios, sesiones y revocaciones | Estado | auth origen → auth destino | MIGRATION_BLOCKER | Recuentos presentes; no se ha restaurado ni validado continuidad | Bloquear corte hasta ensayar un único escritor, refresh y reversión con escrituras | #186 | PARTIALLY VERIFIED |
| Automatizaciones y funciones dinámicas | Ejecución | externo → contrato o DB | UNKNOWN | Catálogo no cubre código dinámico, cron, mounts o sistemas externos | Inventario agregado, revisión de propietarios y ensayos | #184 | UNKNOWN |
