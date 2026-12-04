# CT637 · Oficialización como entorno QA compartido

4 de diciembre de 2026, Europe/Madrid. Fase 7. Estado: **PROPUESTA**.
Ronda `implementation`; base `14379a201f6f1ed02e10cf1ed498682ac8d2392e`;
rama `docs/ct637-shared-qa-governance`; worktree
`/home/jainer/work/mailerblend-platform-infra-ct637-shared-qa`. [PR #269](https://github.com/eduardo152030/mailerblend-platform-infra/pull/269).

## Alcance

Adoptar la política proporcionada por el Product Owner para designar CT637 como
**Official Shared QA Environment**, crear `docs/runbooks/CT637-SHARED-QA.md` y
reconciliar inventario, AGENTS, notas y runbooks de Sistenovo/LSS. Conservar VMID,
hostname, DNS, Terraform, servicios y proyectos Compose. No incluye Wave 3,
infraestructura, despliegues, migraciones ni aceptación productiva.

## Evidencia de partida

- Regla 13 previa limitada a aceptación CT637; debe ampliarse a uso compartido.
- LSS README y lifecycle lo describían como no instalado, pero LSS-OCI-DISTRIBUTION
  registra despliegue y pruebas posteriores.
- Lectura estricta 04/12/2026 vía `pve`/`pct exec`: `sistenovo-crm-qa` running(10),
  `lss-integrated-qa` running(12), `lss-migration-rehearsal` running(1) y
  `lxc-monitoring` running(1). Hostname/VMID correctos.
- Muestra puntual: 30 GiB rootfs/20 GiB libres; 6.144 MiB RAM/4.593 disponibles;
  2.048 MiB swap sin uso. No constituye reserva de capacidad.
- `sistenovo-crm-qa` status activo; `runtime/lifecycle.sh check` devolvió
  `Connection refused`. No se reinició ni modificó nada y no se declara PASS.
- El acceso SSH directo no se usó: alias no resuelto y host key de la IP no
  conocida. Se mantuvo verificación estricta y se utilizó la vía PVE documentada.

## Criterios de aceptación

- Regla 13 cubre usuarios, uso, reutilización previa, proyectos, aislamiento,
  autonomía rutinaria acotada, onboarding, mocks, fixtures/Mailpit, concurrencia,
  capacidad, evidencia, limpieza, rollback y autorizaciones.
- El runbook compartido enlaza procedimientos existentes sin duplicarlos ni
  inventar accesos, rutas, endpoints o credenciales.
- Inventario y NOTES reflejan el carácter compartido y proyectos actuales; los
  artefactos generados se actualizan solo con el generador soportado.
- README/runbooks LSS distinguen definiciones candidatas históricas del runtime
  actual y conservan las pruebas de aceptación pendientes.
- Enlaces relativos, YAML/JSON, freshness, diff y ausencia de secretos PASS.

## Adopción y reversión

Cambio de gobernanza de riesgo alto. Requiere revisión independiente de otra
sesión y posterior aceptación del Product Owner para el SHA final conforme a la
regla 06 vigente en `main`; esta propuesta no autoriza su propia integración.
Reversión mediante revert PR bajo la política vigente, sin recuperación de
infraestructura. La fusión no autoriza uso o despliegue fuera de los límites
documentados.
