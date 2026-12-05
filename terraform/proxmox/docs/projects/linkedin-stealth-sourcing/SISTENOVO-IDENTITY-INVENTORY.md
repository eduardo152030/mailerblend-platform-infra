# Sistenovo — inventario de identidad y provenance

- **Documento:** `sistenovo-identity-inventory-v1`.
- **Estado:** IMPLEMENTADO PARA REVISIÓN PO/técnica; no es una migración aprobada.
- **Base:** `f0bbd5a9887be485135c76be7d0072c0f381484c`.
- **Issue:** #190. Decisión de principio: ADR-001, PO-DECISION-01.

## Alcance y método

Sistenovo es la única identidad comercial activa para **nueva** actividad LSS.
Nucleotecnológico/Núcleo Tecnológico permanece como provenance histórica. No se
renombran registros, particiones contables, dominios técnicos ni evidencias.

Cobertura de fuente en la base indicada: búsqueda insensible a mayúsculas de
`n[úu]cleo[ _-]?tecnolog`, `nucleotecnologico`, `NovaTech`, `Sistenovo`,
`Mailerblend`, dominios y URLs en CRM, workers, n8n y documentación LSS. Se
revisaron además seeds 10/11/12/13, templates/KB, UI, constantes de autorización
y scripts históricos. No se exportaron registros comerciales ni valores de notas
privadas. Las rutas agrupadas comparten disposición; no implica que todo su
contenido sea actual.

## Inventario y disposiciones

| Fuente o conjunto | Referencia | Disposición | Acción y límite |
|---|---|---|---|
| `crm-ui/.../index.html`, `CRMLayout.tsx`, `LoginPage.tsx` (`form_entries`) | Sistenovo CRM | **ACTIVE** | Conservar; nueva actividad LSS debe resolver identidad/version mediante #239. |
| `LoginPage.tsx` (rama no `form_entries`), `docs/style-fixer.md`, `docs/ui-crm-core-agent-code-reviewer.md` | NovaTech Solutions / grafías Núcleo | **REVIEW** | No son una identidad LSS aprobada. Sustituir solo por configuración Sistenovo en el flujo LSS; documentos históricos permanecen. |
| `database-schemas/11_linkedin_populate_knowledge_base.sql` | Encabezado Núcleo; ICP, pains, precios, SLA 2h, monitorización 24/7 y claims | **HISTORICAL + REVIEW** | Seed histórico inalterado. Ningún detalle se reutiliza como oferta actual sin #225/#226 y aprobación PO. |
| `database-schemas/12_linkedin_migration_invite_templates.sql` | Templates asociados a packs y claims históricos | **REVIEW** | No publicar como Sistenovo hasta versionar contenido, variables, aprobación y rollback en #226/#239. |
| `database-schemas/13.1_linkedin_queries_seed_data.sql`, `13.linkedin_queries_kb_tables.sql` | Queries/contexto de packs sin identidad comercial explícita | **REUSE AFTER REVIEW** | Conservar contexto técnico; #219 debe mantener pack/query/version y excluir claims no aprobados. |
| `database-schemas/00_crm_schema_v2_robusto.sql`, `10_linkedin_migrations_linkedin_sourcing.sql` | GUARDIAN/MOTOR/FORTALEZA, estados y campos técnicos | **ACTIVE technical / HISTORICAL semantics** | Conservar compatibilidad. No usar estados legacy como evidencia de envío ni convertir constraints en reglas comerciales aprobadas. |
| `api/app/core/crm_access.py`, `api/app/routers/v1/gastos.py`, `09_add_gastos_project_key.sql` | `Nucleo_tecnologico`, `Mailerblend`, `SHARED` | **ACTIVE non-LSS / HISTORICAL provenance** | Particiones de gastos/autorización; no renombrar ni incluir en migración comercial LSS. |
| `components/gastos/*`, `feed_data_crm_pg.py`, `crm-auth/rehearsal/migration.py`, `crm-notifications/release.py` | Las mismas particiones en UI, fixtures y release | **ACTIVE non-LSS / HISTORICAL fixtures** | Preservar compatibilidad y fixtures. Sin cambio para #190. |
| `infra-pulpo/NOTES.md`, `scripts_y_notas/notas`, hostnames `*.mailerblend.com` | Dominios técnicos y contacto histórico | **ACTIVE technical / HISTORICAL contact** | DNS/TLS fuera de alcance. El archivo de notas requiere tratamiento privado/security review; no copiar contenido a issues/PR. |
| `scripts/LinkedIn_Stealth_Sourcing_test_all_state_v1.sh`, `_v2.sh` | Referencias históricas de journeys antiguos | **HISTORICAL / superseded target** | No ejecutar como aceptación actual. Conservar evidencia; retiro seguro pertenece a #218/#238. |
| `ARCHITECTURE.md`, `SECURITY-AND-RISKS.md`, ADR-001/002 | Evidencia y decisiones históricas | **HISTORICAL / ACTIVE decision** | Preservar hallazgos fechados; enlazar este inventario sin reescribir evidencia. |
| `services/infra-sistenovo-qa/lss/` | `lss-*.qa.test`, identidad sintética aislada | **ACTIVE synthetic technical** | No son dominios comerciales públicos. Mantener aislamiento y no promoverlos a producción. |

## Cambios requeridos, responsables y reversión

| ID | Cambio requerido | Owner | Dependencia | Rollback / recuperación |
|---|---|---|---|---|
| IDN-01 | Esquema de configuración con `commercial_identity`, `configuration_version`, `valid_from`, fuente y aprobación | CRM backend | #239 | Versión aditiva; desactivar la nueva versión y leer la anterior. Nunca borrar historia. |
| IDN-02 | Resolver Sistenovo/version solo en leads, drafts y eventos nuevos | CRM backend + workers | IDN-01 | Feature flag/contrato anterior; registros históricos intactos. |
| IDN-03 | Dry-run de referencias legacy con counts/dispositions, sin valores personales | CRM backend | IDN-01 | Reporte repetible; ninguna escritura histórica. Rollback = no aplicar. |
| IDN-04 | Reconciliar proposiciones, ICP y evidencia de GUARDIAN/MOTOR/FORTALEZA | Product Owner + CRM | #225, IDN-01 | Conservar seed histórico; retirar solo la nueva versión no aprobada. |
| IDN-05 | Versionar templates y claims aprobados para revisión humana | Product Owner + CRM frontend | #226, IDN-04 | Volver a template/version anterior sin despacho automático. |
| IDN-06 | Configurar la identidad de la rama LSS de Login/UI sin hardcodear una nueva | CRM frontend | IDN-01, #206 | Revertir a la versión de configuración previa; sin cambios en gastos. |
| IDN-07 | Mantener dominios técnicos y notas privadas fuera de exports comerciales | DevOps/SRE + seguridad | #215/#233 | Sin migración; cualquier remediación sensible requiere tarea y backup propios. |

Cada ejecución de IDN-01…06 exige fixtures nuevos Sistenovo e históricos
Nucleotecnológico, prueba de restart/read compatibility, actor autorizado y evento
de auditoría. Una migración productiva concreta requiere revisión, backup, dry-run,
responsable y autorización separados; este documento no la autoriza.

## Información comercial pendiente de PO

#225 debe consolidar, por pack: servicios incluidos/excluidos, ICP/industrias y
geografías, umbrales si aplican, roles, señales positivas/negativas, fuentes de
evidencia, disqualifiers, research depth, weights, claims y journey de conversión.
Precios, SLAs, garantías y compromisos históricos están **NO APROBADOS** para uso
actual. La ausencia de esos datos no bloquea IDN-01/02/03 ni las pruebas técnicas;
bloquea únicamente la activación de contenido/reglas que los necesite.

## Criterios y evidencia de #190

- [x] Referencias legacy de dominios, constantes, templates, KB y datos clasificados.
- [x] Requisitos Sistenovo y provenance histórica versionados en este documento/ADR-001.
- [x] Cada cambio requerido tiene owner, dependencia y rollback.
- [x] No se inventan ni aprueban detalles comerciales actuales.
- [ ] Revisión PO/técnica del documento y de su commit exacto.
- [ ] #225/#239 enlazan `sistenovo-identity-inventory-v1` en su implementación.

No hay despliegue ni aceptación productiva asociados a este inventario.
