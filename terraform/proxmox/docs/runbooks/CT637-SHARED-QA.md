# CT637 · Official Shared QA Environment

Documento operativo de entrada para CT637 (`infra-sistenovo-qa`). La política
obligatoria es la [regla 13](../../.clinerules/13-ct637-qa-acceptance.md). Este
runbook no sustituye los procedimientos detallados de cada proyecto ni concede
permisos adicionales.

## 1. Propósito e identidad

CT637 es el entorno oficial compartido para integración y aceptación QA de
proyectos compatibles y autorizados. Evalúa primero sus capacidades antes de
proponer infraestructura QA permanente adicional.

| Elemento | Identidad estable |
|---|---|
| VMID | `637` |
| Hostname técnico | `infra-sistenovo-qa` |
| Denominación funcional | **Official Shared QA Environment** |
| Runtime | Debian 12, LXC no privilegiado, Docker Compose |
| Titular de la infraestructura | Product Owner; operadores delegados según alcance |
| Inventario | [infra-sistenovo-qa.yml](../../inventory/services/infra-sistenovo-qa.yml) |

No se renombran el CT, DNS, recurso Terraform, servicios ni proyectos Compose.
El nombre histórico Sistenovo no limita su uso compartido.

## 2. Proyectos, propiedad y estado verificado

Lectura estricta mediante PVE el 04/12/2026: VMID running, hostname correcto y
los cuatro proyectos siguientes activos. Es una observación puntual, no aceptación
funcional permanente.

| Proyecto Compose | Responsable/ámbito | Estado observado | Recursos y límites |
|---|---|---:|---|
| `sistenovo-crm-qa` | Sistenovo QA | 10 contenedores | Persistente; base `sistenovo_qa` y volumen `sistenovo-crm-qa_qa_postgres` protegidos. [Runbook](../../services/infra-sistenovo-qa/runtime/README.md). |
| `lss-integrated-qa` | LinkedIn Stealth Sourcing QA | 12 contenedores | Runtime aislado con recursos propios. [README](../../services/infra-sistenovo-qa/lss/README.md). |
| `lss-migration-rehearsal` | LSS; ensayos desechables | 1 contenedor | No es almacenamiento persistente ni autoriza borrar otros proyectos. |
| `lxc-monitoring` | Observabilidad CT637 | 1 contenedor | Preservar durante cualquier prueba o recuperación. |

Alta posterior verificada el 07/12/2026, issue #314: `agent-notifications-qa` ejecuta seis contenedores propios para gateway n8n, outbox EVA, PostgreSQL y mock Telegram. Red, bases, volúmenes, secretos y resultados aislados; puertos loopback 18120–18122. Primera aceptación 11/11 y TEST real 6/6 PASS; `review-01` amplía a 16/16 herméticos y 503 sin nuevos mensajes reales. Secreto temporal eliminado y mock restaurado. [Plan](../roadmap/planes/AI-AGENT-TELEGRAM-NOTIFICATIONS.md) · [matriz review-01](../roadmap/planes/AI-AGENT-NOTIFICATIONS-REVIEW-01.md) · [lifecycle](../../services/infra-sistenovo-qa/agent-notifications/lifecycle.sh).

La evidencia de activación y sus límites está en
[LSS OCI Distribution](../roadmap/planes/LSS-OCI-DISTRIBUTION.md). La matriz UI
completa y la aceptación productiva de LSS no quedan acreditadas por ese despliegue.

## 3. Capacidades y aislamiento

Existen componentes reales PostgreSQL, GoTrue/JWT, CRMAPI, frontends, n8n, Redis,
workers, gateways, Mailpit, navegador/mocks y observabilidad según proyecto. Los
proveedores externos pueden simularse; el componente interno objeto de la prueba
debe ser real cuando su comportamiento se evalúa.

El host es compartido, pero cada aplicación conserva proyecto Compose, redes,
volúmenes, bases/roles, credenciales, configuración y puertos aislados. No uses
recursos de otro proyecto ni asumas que una instancia existente sea compartible.

## 4. Acceso aprobado y descubrimiento

La vía verificada para diagnóstico de lectura es SSH estricto al alias `pve` y
`pct exec` sobre VMID 637. No desactives host checking ni uses `/dev/null`.

```bash
ssh -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile="$HOME/.ssh/known_hosts" -o BatchMode=yes pve \
  'pct status 637; pct exec 637 -- hostname; pct exec 637 -- docker compose ls'
```

Para inventariar contenedores y publicaciones sin consultar entornos privados:

```bash
ssh -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile="$HOME/.ssh/known_hosts" -o BatchMode=yes pve \
  "pct exec 637 -- docker ps --format '{{.Names}}\\t{{.Status}}\\t{{.Ports}}'"
```

`docker compose ls` muestra los archivos de configuración activos. Para endpoints,
DNS, TLS, credenciales o puertos concretos, consulta el inventario y el runbook del
proyecto; no copies valores históricos sin revalidarlos ni imprimas secretos.
Las modificaciones siguen IaC/scripts autorizados, no comandos SSH imperativos.

## 5. Comprobaciones rutinarias

Dentro de una tarea QA autorizada no hace falta confirmar cada lectura, health
check, test, fixture o limpieza sintética propia prevista. Identifica siempre el
proyecto y conserva evidencia.

Sistenovo tiene lifecycle propio. Estado comprobado con:

```bash
ssh -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile="$HOME/.ssh/known_hosts" -o BatchMode=yes pve \
  'pct exec 637 -- bash /opt/sistenovo-qa/runtime/lifecycle.sh status'
```

`runtime/lifecycle.sh check` existe para comprobar CRMAPI/GoTrue, pero el
04/12/2026 terminó con `Connection refused` pese a los contenedores activos. No
se reinició nada. No declares ese check como PASS ni lo uses como evidencia de
aceptación hasta diagnosticar el endpoint mediante el procedimiento Sistenovo.

Para LSS usa exclusivamente la identidad, env privado, dry-run y lock documentados
en [QA Lifecycle](../projects/linkedin-stealth-sourcing/QA-LIFECYCLE-RUNBOOK.md).
Su `describe` no contacta Docker y `ps` queda limitado al proyecto indicado.

## 6. Integración y E2E sintético

1. Selecciona issue/PR, commit y criterios de aceptación.
2. Comprueba que el candidato desplegado coincide con SHA/digest revisados.
3. Usa componentes internos reales y providers externos simulados cuando proceda.
4. Ejecuta los comandos del proyecto; no sustituyas su lifecycle por Docker manual.
5. Registra PASS, FAIL, omitidos, limitaciones e impacto en otros proyectos.

- Sistenovo: [runtime, integración, candidatos y regresión](../../services/infra-sistenovo-qa/runtime/README.md)
  y [comprobador versionado](../../scripts/sistenovo-qa.py).
- LSS: [deployment](../projects/linkedin-stealth-sourcing/QA-DEPLOYMENT-RUNBOOK.md),
  [lifecycle](../projects/linkedin-stealth-sourcing/QA-LIFECYCLE-RUNBOOK.md) y
  [README](../../services/infra-sistenovo-qa/lss/README.md). `e2e_smoke.py` es un
  smoke hermético, no la matriz completa ni aceptación productiva.

## 7. Versiones candidatas y onboarding

Un candidato debe tener fuente, artefacto inmutable, digest, migraciones y
configuración trazables. Reutiliza distribución privada verificada; no recompiles
en CT637 innecesariamente. El despliegue o migración requiere autorización para
ese runtime y alcance aunque el código ya esté fusionado.

Para incorporar un proyecto, evalúa primero CT637, estima capacidad, diseña
recursos aislados, obtén autorización, implementa IaC/versionado, prueba regresión
de los proyectos existentes y registra responsable, inventario, acceso, lifecycle,
limpieza y rollback. Los criterios completos están en la regla 13, sección 10.
No crees otro LXC permanente sin justificación y autorización.

## 8. Mailpit y fixtures

El correo ordinario de pruebas va solo al Mailpit del proyecto o al mecanismo
sintético autorizado; nunca a destinatarios reales. Descubre el acceso en el
runbook del proyecto, sin inventar URL/puertos ni publicar credenciales.

Usa fixtures sintéticas, identificables, reproducibles y con prefijo/UUID sin
colisiones. Deben pertenecer al proyecto y tener limpieza dirigida. No copies
producción ni uses credenciales productivas sin una autorización y controles
específicos. No actives providers, campañas, invitaciones o comunicaciones reales.

## 9. Concurrencia y capacidad

Antes de una carga intensiva, inspecciona capacidad sin exponer datos:

```bash
ssh -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile="$HOME/.ssh/known_hosts" -o BatchMode=yes pve \
  'pct exec 637 -- df -h /; pct exec 637 -- free -m'
```

La muestra del 04/12/2026 mostró 30 GiB de rootfs, 20 GiB libres, 6.144 MiB RAM,
4.593 MiB disponibles y 2.048 MiB swap sin uso. Revalida siempre; no es una
reserva. Coordina sesiones del mismo proyecto y respeta locks. LSS serializa E2E y
rehearsal con su lifecycle; no ejecutes builds, E2E, migraciones o restores pesados
incompatibles en paralelo. Consulta la
[evaluación de capacidad](../projects/linkedin-stealth-sourcing/CT637-CAPACITY-ASSESSMENT.md)
como antecedente, no como medición actual. Nunca redimensiones sin autorización.

## 10. Preservación, evidencia y limpieza

Antes y después compara proyectos, contenedores, salud y recursos relevantes.
`docker ps`/Compose running no prueba por sí solo aceptación funcional. Detén la
operación si aparece impacto cruzado o identidad inesperada.

Registra fecha Europe/Madrid, issue/PR, SHA/digest, proyecto, casos y resultados,
omitidos, limitaciones, incidencias, evidencia sanitizada e impacto en otros
proyectos. Distingue implementación, CI, despliegue, aceptación QA y producción.
No alteres evidencia histórica para reflejar el estado actual.

Limpia solo fixtures/recursos temporales propios mediante el procedimiento del
proyecto. No uses `prune`, `down` global, `down -v`, borrado de volúmenes/redes
ajenas ni restauraciones sobre entornos persistentes. El borrado de rehearsal
requiere los acknowledgments y autorización descritos en su lifecycle.

## 11. Recuperación y autorizaciones adicionales

Enlaces de recuperación:

- [Rollback LSS](../projects/linkedin-stealth-sourcing/QA-ROLLBACK-RUNBOOK.md).
- [Backup/restauración LSS](../projects/linkedin-stealth-sourcing/CT637-BACKUP-RESTORATION-PLAN.md).
- [Runtime y rollback Sistenovo](../../services/infra-sistenovo-qa/runtime/README.md).

Antes de riesgo material verifica backup/restaurabilidad, recursos, disparadores,
responsable y ventana. Ante regresión detén la causa, conserva evidencia y aplica
solo el rollback autorizado del proyecto causante.

Requieren autorización adicional: cambios de infraestructura/capacidad/red,
firewall/DNS/TLS/proxy, secretos, despliegues o migraciones fuera del alcance QA
vigente, acciones destructivas no previstas, riesgo para otros proyectos,
operaciones externas y producción. Se mantienen IaC, revisión independiente y
aceptación exacta de riesgo alto. Un merge no autoriza despliegue y esta política
no autoriza su propia integración.
