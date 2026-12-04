# CT637 — cualificación para LSS QA

> **Reconciliación 04/12/2026:** la expansión ya está aplicada (4 vCPU, 6144 MiB,
> 2048 MiB swap, 30 GiB), LSS tiene 12 contenedores activos y el aislamiento real
> pasó. Esto sustituye el bloqueo de recursos histórico, no la cualificación final.
> PR #286 registra la matriz actual; SIS-03…07/10 y el CRM-13 del OCI antiguo
> impiden todavía cerrar #240.

**Fecha de evidencia histórica:** 03/12/2026, 14:07–14:20 UTC. **Nivel:** observación de
solo lectura + preparación local.

**CT637 QUALIFIED SUBJECT TO RESOURCE EXPANSION.** Además son obligatorias las
remediaciones de aislamiento y las pruebas pendientes de este documento. No es
una cualificación final.

Método: SSH estricto a PVE y `pct exec` exclusivamente para lectura. No se
imprimieron variables de entorno, secretos, registros comerciales ni dumps. Las
consultas PostgreSQL usaron una transacción `READ ONLY` y devolvieron solo
metadatos. No se ejecutaron comandos Docker mutantes ni cambios en producción.

## Inventario verificado

| Elemento | Estado observado |
|---|---|
| Identidad | VMID 637, hostname `infra-sistenovo-qa`, running, Debian 12 |
| LXC | No privilegiado; `keyctl=1,nesting=1`; AppArmor del proceso `unconfined` |
| Recursos | 3 vCPU, 3072 MiB RAM, 1024 MiB swap, rootfs 15 GiB |
| Disco | 5.1 GiB usados y 8.9 GiB libres (37%) |
| Red | `192.168.1.74/24`, gateway `192.168.1.254`; `net0 ip=dhcp`, sin reserva probada |
| Docker | Compose 5.7.1; proyectos `sistenovo-crm-qa` (10) y `lxc-monitoring` (1) |
| Almacenamiento | 58 imágenes/2.743 GB; un volumen/73.5 MB; `/var/lib/docker` 1.3 GiB |
| Persistencia | `sistenovo-crm-qa_qa_postgres`, 71 MiB; bind mounts de runtime de solo lectura |
| Puertos | Solo `192.168.1.74:18443` y `192.168.1.74:8085`; API, UI y Mailpit sin publicar |
| Redes | `default` e `ingress` internas; `candidate-edge` y monitoring no internas; IPv6 deshabilitado |
| Salud | PostgreSQL, Mailpit y cAdvisor healthy; los demás running sin healthcheck declarado |
| Monitorización | Node Exporter y cAdvisor UP en CT610; targets etiquetados VMID 637 |

## Revisiones desplegadas

- CRM API y worker: imagen `sha256:64c3da9019aac7c7d0cca5ce6c2de8e46b55eda1501fdc4cda5c229c7ce1c0fa`.
- CRM UI: `sha256:7c663121554e59389c7ec43de265a2e5e33edb8444179bf7ec69e425baf492b9`.
- Ambas imágenes llevan revisión OCI `c8def932302c865477c46b399dc8cc40d34f5bc8`.
- Runtime declara `8c787ee5c4fa8ba4311c2643cfa4a6ea3dc9136e`, Lambda
  `f17705a6f07a380ef0c0bfcc2210ee96cd634ce7` y Web
  `bb7014922cbb8baf1e2e5d9a9db785a5af89bb73`.
- PostgreSQL 16.16; digest `f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d`.
- GoTrue v2.197.0, Mailpit v1.26.0, Nginx 1.28.0-alpine y cAdvisor fijado por digest.

## Base de datos y autenticación

La base activa es `sistenovo_qa`, 16.006.167 bytes, `archive_mode=off`. Existen
`postgres` y `sistenovo_qa`; roles separados `crm_auth`, `crm_qa` y roles offline
sin superusuario/BYPASSRLS salvo `postgres`. Están presentes tablas de captación,
atribución, conversiones offline y las cinco tablas legacy `linkedin_*`. El
constraint `webform_ads_evidence_state_check` incluye `SNAPSHOT_VALIDATED`,
evidencia del marcador L4/27. Solo GoTrue tiene `auth.schema_migrations`: no hay
ledger de versiones CRM. Por ello no se afirma una lista completa de migraciones
a partir del estado de tablas; el ensayo debe construir una secuencia explícita.

GoTrue comparte la base actual pero usa esquema `auth`; el issuer histórico es
el origen QA documentado. El candidato LSS usará issuer
`https://lss-crm.qa.test/auth/v1`, audience `authenticated`, claves y roles
sintéticos propios. No se reutilizarán JWT ni secretos entre proyectos.

## Declarado frente a desplegado

- CPU/RAM/swap/disco/VMID/DHCP coinciden con `inventory/services/infra-sistenovo-qa.yml`.
- El inventario aún dice “pendiente aplicar Terraform/validar red”, SSH pendiente,
  backup pendiente y dominios vacíos: está desactualizado frente al QA integrado.
- `services/infra-sistenovo-qa/NOTES.md` describe intención futura y omite L3/L4,
  atribución, offline, redes internas y revisiones actuales.
- El Compose Git conserva tags mutables para PostgreSQL/Nginx; los digest locales
  permiten identificar lo desplegado, pero no hacen reproducible el archivo Git.
- El volumen y las tablas legacy confirman que no puede tratarse CT637 como un
  entorno vacío ni reconstruirse con `down -v`.

## Servicios reutilizables y límites

Se conservan para regresión estable: API/UI/GoTrue, PostgreSQL actual, Mailpit,
Nginx/TLS, preview, lead gateway, notification worker, DNS de CT109 y métricas
CT610. No se sustituyen por candidatos #244/#245. Los candidatos LSS usan otro
proyecto y bases/instancias propias. Mailpit y PostgreSQL estables no se comparten
con ensayos destructivos: compartir sus redes internas exigiría modificar el
proyecto existente y ampliaría el dominio de fallo.

Faltan n8n QA, Redis QA, Signals Worker candidato, mocks de discovery/Places/
PageSpeed/Cal.com, runner E2E y un almacén de resultados. No se incluye browser
worker ni ninguna ruta de login, búsqueda, invitación o mensaje de LinkedIn.

## Backups y disponibilidad

Existen directorios manuales `sistenovo-qa-l3`, `sistenovo-qa-4a` y
`sistenovo-qa-l4` del 02/12/2026 (aprox. 1.3 GiB total), con dumps, TOC, runtime,
imágenes y checksums. PVE solo programa CT630/631. No hay schedule CT637, copia
off-host ni restauración actual demostrada. Son material de rollback útil, no
prueba de RPO 24 h/RTO 4 h/30 días.

## Puertas antes de cualquier despliegue

1. Aprobar Profile B, ventana y backup/restauración previos.
2. Construir y revisar artefactos inmutables y manifiesto; #192 permanece abierto.
3. Añadir endpoints mock al worker o mantener su prueba válida como BLOCKED.
4. Aplicar y probar aislamiento efectivo, incluidos Docker FORWARD/DOCKER-USER,
   IPv6, producción, DNS, SMTP y egress, sin confiar solo en redes `internal`.
5. Ejecutar matriz Wave 1, regresiones Sistenovo, recuperación y observabilidad.
6. Revisión independiente del SHA/base y aceptación PO; despliegue aparte.

## Preservación consolidada

`CT637-PRESERVATION-MANIFEST.json` fija IDs/digests/revisiones, proyectos, redes,
volumen/mounts, recursos, puertos, firewall ownership, base/migraciones, rutas
DNS/TLS, targets y contrato de regresión. Las pruebas funcionales que escriben
fixtures no se ejecutaron bajo solo lectura. `CT637-BACKUP-RESTORATION-PLAN.md`,
`SISTENOVO-QA-REGRESSION-BASELINE.md` y `QA-LIFECYCLE-RUNBOOK.md` son obligatorios
antes de Gates B/D/E. Gate C fue reconciliado con el state autoritativo: plan
0 add/1 update in-place/0 destroy, tags preservados. Apply y receta de disco siguen
no autorizados; revisión independiente y ventana obligatorias.
