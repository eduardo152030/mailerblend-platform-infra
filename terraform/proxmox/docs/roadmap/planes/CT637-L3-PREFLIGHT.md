# CT637 · Preflight L3 de atribución Sistenovo

02/12/2026, Europe/Madrid. Épica #153 y tareas #154, #156 y #157.
**L3-A BLOCKED**, auditoría efectiva de solo lectura completada con gates
pendientes o fallidos. **L3-B NOT EXECUTED**. No se instaló ni migró nada.

## Alcance y checklist

- [x] L3-A. Validar checkpoints, consultar CT637 por SSH con host key
  verificada y obtener metadatos de runtime, catálogo, red y certificados.
- [x] Artefactos. Verificar bundle local, diff, manifest, SHA de fuentes
  y hashes de bundles existentes. Separar imagen desplegada y candidata.
- [ ] L3-B. Requiere todos los PRE en PASS y revisión favorable
  independiente del SHA Web exacto. Autorización condicionada,
  sin autorización adicional general una vez acreditada cada condición.
- [x] QUALITY-02 independiente. Resolver errores lint de #160 y verificar
  compatibilidad de las correcciones con snapshots combinados locales.
- [x] Evidencia y Draft PR existentes. Conservar aceptación L2 de 40/40.

## Evidencia efectiva

Se usaron `pct status 637`, `pct config 637`, `pct exec 637`, `df`,
`ip`, `docker ps/inspect`, `ss`, `sha256sum`, SQL con
`default_transaction_read_only=on`, `getent`, `curl -I` y verificación
TLS con hostname. No se consultaron filas comerciales ni valores secretos.

- VMID **637**, hostname **infra-sistenovo-qa**, running, no privilegiado,
  3 vCPU, 3072 MiB, raíz 15 GiB con 11 GiB disponibles. AppArmor LXC sin
  confinamiento. eth0 192.168.1.74/24, ruta por 192.168.1.254.
- Docker mostró API, UI, preview, gateway, worker, TLS upstream, PostgreSQL,
  proxy, GoTrue, Mailpit y cAdvisor activos. PostgreSQL, Mailpit y cAdvisor
  tenían healthchecks healthy. Los demás mostraron running, sin deducir
  healthchecks adicionales. BD PostgreSQL 16.16 `sistenovo_qa`, 15 MB,
  volumen propio `sistenovo-crm-qa_qa_postgres`, archive_mode off.
  No se observaron montajes de datos CRM productivos.
- API, gateway, worker, auth, PostgreSQL y Mailpit se conectan a la red
  interna Compose. Proxy, preview y upstream TLS tienen además red
  ingress no interna. Preview y CRM proxy publican solo a loopback
  18096/18095. TLS upstream publica 18443 en todas las interfaces y el
  Nginx interno admite 192.168.1.71 (CT109). PostgreSQL, API y Mailpit
  carecen de puertos publicados.
- DNS observado desde LAN: `qa-web.mailerblend.com` y
  `qa-crm.mailerblend.com` resuelven a **192.168.1.71**. HTTPS con trust y
  hostname válidos. Let's Encrypt YR1, 20/11/2026 15:51:59 UTC a
  18/02/2027 15:51:58 UTC. HEAD Web anónimo 401 y CRM 200; ambos noindex.
  HTTP 200 del frontend CRM no concede acceso a datos.
- La preview instalada enruta solo `/api/leads/submit`. Gateway tiene
  origen `https://qa-web.mailerblend.com`, destino `http://api:8080`
  y SMTP Lambda apagado. El proxy CRM tiene un prefijo genérico `/_svc/`
  hacia API. HEAD a los tres endpoints internos dio 404 en el binario
  previo, lo que no demuestra una denegación del proxy al instalar V1.
  Se requiere denegar esas rutas explícitamente y verificar el plano
  público y el privado en el candidato desplegable.
- Existen recibos y outbox y se observaron 21 constraints en formulario,
  oportunidad y recibo. Extensiones `pg_trgm`, `uuid-ossp` y `plpgsql`.
  Roles postgres (owner/superuser), crm_qa y crm_auth (login sin superuser
  o bypass RLS). crm_qa tiene SELECT/INSERT en recibo y crm_auth carece
  de ambos. Tablas de intentos, evidencia, atribución, identidad y
  supresión aún ausentes. Baseline requiere 21 antes de 22, con ingress
  cerrado y con grants explícitos para el nuevo esquema.
- `qa.env` observado 0600 root:root. Ingest secret presente y JWT en API.
  No se observaron claves de autoridad o identidad ni scope V1 en los
  servicios que los requieren. Mailpit está solo en red interna.
  GoTrue y worker configuran `mailpit:1025`; no se observó variable de
  relay en el contenedor inspeccionado. No se envió ningún correo.
- No se identificó un backup QA verificable en el barrido acotado de
  `/opt/sistenovo-qa` y `/var/backups`. Se conservan versiones observadas
  para definir rollback. La comprobación de recuperación requiere un
  backup verificable y un gate de ingress, con revisión de compatibilidad
  antes de reabrir. No se ensayó restore ni se activó WAL en CT637.

### Artefactos desplegados y candidatos

| Componente | Evidencia actual en CT637 | Candidato previsto |
|---|---|---|
| CRMAPI | Tag r16-37a6842be31c031bb905a5f5a1d7cc8f694105bb, image ID `sha256:c4c6b90428e50fec5fe90d398ba9becb2fe215c6f86028bb12d5663241ad7f96` | Código de aplicación de #159 `3bd4793eb16f32d2f54491866ba20b876017aabb`; pendiente imagen candidata OCI |
| CRM UI | Mismo tag de revisión, image ID `sha256:d32faecdd7bcf5c1449559f34e3fc0e7d095af48d606ffd5d3629f1ed2dd0724` | UI de #159, pendiente imagen candidata OCI |
| Lambda | Bundle `31ba13f44d66def6a448eae37fbe7a6f78dbc58dbab094f054651cb57924e176` | SHA `f17705a6f07a380ef0c0bfcc2210ee96cd634ce7`; bundle `3e79b96663819ed2322e75efce8aeb65c3ae0c542e4f32c64c8a10a2526f8b70` |
| Web | SHA-256 de index `ba93ac2aa56b6ac0ed6d9d06f66542267d00f3ef494832014c84f0c03c062e83`; commit desplegado sin identificar | SHA local `40e272bc3401c79944687bdf0157b7055addaa4e`, pendiente artefacto específico CT637 |
| Runtime | Gateway `7db905b630eccfe3e1a7ac21c57e6cb16efbc1be942eac387910a4a693c6c8ff`, preview `81155431d57a7ad4876aca2781b90c45d34066ea30ae4a3a320f16804e8026c1`, upstream `81ea298f8bcf9c0fe9bef64ca4551e37c205708a3e99b0197807026642424333` | Override candidato, restricciones proxy y paquete de instalación por validar |

Rutas versionadas. [Inventario](../../../inventory/services/infra-sistenovo-qa.yml),
[Compose QA](../../../services/infra-composable-crm/compose/sistenovo-qa/compose.yml),
[Runtime, gateway, nginx y lifecycle](../../../services/infra-sistenovo-qa/runtime/README.md).
La infraestructura se deriva del inventario YAML desde el Terraform de
Proxmox. El ciclo de vida está versionado y el paquete candidato para
este cambio sigue pendiente de ensayar. Los image IDs observados describen
los contenedores actuales y no acreditan un paquete OCI para L3-B.

### Paquete para revisión independiente Web

El bundle requiere remoto `6fb3355629382bba8eeb6f9c09a2f374a225137d`.
`git bundle verify`, `sha256sum -c SHA256SUMS`, inventario y diff íntegro
confirmaron la revisión local exacta y árbol limpio. SHA-256 del bundle
`eb186ed69ff0069b96182d85ad62379f3859887abc879204bd435c981af7b613`.
SHA-256 del diff completo
`fd59e659afc4270a5edda55223962b86784b0e21667c7c12b9373d049c6f6b78`.
Los cuatro Draft remotos no mostraban revisiones favorables, y Web remoto
tiene un HEAD anterior. La verificación propia no sustituye PRE-06.

Para reproducir el build previamente probado, usar esbuild para Lambda
Node 20 desde el lockfile y Vite para Web con modo
`attribution-integrated-qa`, origen exacto
`https://qa-local.example.test:8443`, URL de submit de ese origen y
flags de captura/transmisión y fixture local. El JS del ensayo tiene hash
`1818c7f75d6d38b9e1405ef1c8a3888ad6d0081436da637208fb3aabbb3c53ac`.
El perfil productivo excluye la fixture. La fixture también pide el nombre
del perfil QA integrado y el origen local exacto, por lo que queda
deshabilitada en el hostname efectivo de CT637. El plan de instalación
necesita una fixture QA aislada, identidad de build y origen expresos y
prueba negativa de producción. Cualquier ajuste exige un SHA nuevo y
revisión independiente de ese SHA. No se relajaron los guardas.

## Gates PRE-01–20

| Gate | Resultado | Evidencia o requisito |
|---|---|---|
| PRE-01 | PASS | VMID, hostname y estado verificados por SSH estricto. |
| PRE-02 | PASS | Topología, servicios, sockets, montajes y estados observados. |
| PRE-03 | BLOCKED | Hash de preview y handler e images observados, falta fuente Web desplegada trazable. |
| PRE-04 | PASS | Los cuatro HEAD remotos iniciales y Web local exacto verificados. |
| PRE-05 | BLOCKED | Bundle/diff Web y bundles L2 íntegros. Faltan imágenes OCI candidatas y bundle Web específico para CT637. |
| PRE-06 | BLOCKED | Falta revisión Web favorable independiente para el SHA exacto. |
| PRE-07 | PASS | DNS privado observado desde LAN, ambos hosts resuelven a CT109. |
| PRE-08 | PASS | TLS del edge con trust, hostname y vigencia comprobados. |
| PRE-09 | FAIL | Faltan bootstrap/receipt en preview actual y denegación explícita de autoridad en proxy CRM candidato. |
| PRE-10 | BLOCKED | Catálogo y permisos de recibos observados. Faltan tablas y grants efectivos V1. |
| PRE-11 | PASS | PostgreSQL 16.16, extensiones y baseline observados. 21 → 22 requeridas. |
| PRE-12 | FAIL | Presencia parcial. Faltan secretos/scope V1 y evidencia de custodia y segregación completa. |
| PRE-13 | BLOCKED | Red interna para core observada. Falta prueba de egress efectiva para el conjunto CT637 y rutas dual-homed. |
| PRE-14 | PASS | Harness browser L2 bloquea terceros; preparar igual allowlist para el hostname QA antes de L3. |
| PRE-15 | PASS | Mailpit healthy, sin puertos publicados, destinos SMTP internos. Entrega pendiente L3. |
| PRE-16 | BLOCKED | Falta verificar backup QA, paquete y binario de rollback compatible. PITR local se conserva. |
| PRE-17 | BLOCKED | ROLLBACK-01 documentado. Falta evidencia del cierre acotado en CT637. |
| PRE-18 | PASS | 11 GiB libres y BD de 15 MB en CT637. |
| PRE-19 | BLOCKED | No se observó volumen compartido o destino directo productivo en rutas inspeccionadas. Falta evidencia efectiva de exclusión de producción en egress y perfil candidato. |
| PRE-20 | BLOCKED | IaC existente, falta paquete candidato exacto con grants/rutas, plan acotado e imágenes verificadas. |

## Resultado L3 y límites

L3-G01–G22 y G24 **BLOCKED** para evidencia operativa L3. G23
**PASS DOCUMENTAL** por matriz local preservada. Los 40 escenarios
se clasifican como evidencia local previa conservada. G25 **PASS** por ausencia de cambios operativos, merges,
producción y Fase 4. Se conserva la matriz E2E-01–40 y sus niveles
locales. No se atribuye nivel L3 a ningún escenario. El PITR previo sigue
siendo L2; un restore destructivo en CT637 queda fuera del alcance.

L3-B queda condicionado por PRE-06, PRE-09, PRE-12 y los demás PRE pendientes. La publicación Web sigue bloqueada
separadamente por webhook activo y falta de auditoría Amplify autenticada.
Mergear requiere integrar y verificar las ramas de lint, resolver
publicación y revisión. Para producción quedan autoridad operativa,
custodia, retención, RPO/RTO, catálogo de importación y conciliación R6.


## QUALITY-02 independiente y combinado local

| Árbol | ESLint | Verificaciones |
|---|---:|---|
| Draft CRM lint #160, `32177deb60b93ad31862b220271725796ab23c40` → `d754d239609484e055f6aabe40225233503f6b2b` | 60/12 → **0/12** | Typecheck, build de producción, Vitest, Chromium con fixtures de dashboard, pipeline, detalle y conversación. |
| CRM #159 código `3bd4793e` + diff completo independiente #160 en copia efímera | **0/12** | Typecheck, build y Vitest. |
| Web `40e272bc` + diff de `c7cf27cc5dc20e7c9f61741cf8c03af2ee20ea09` en copia efímera | **0/8** | Typecheck, build de producción y nueve pruebas de atribución. |
| HEADs de atribución, sin aplicar diffs independientes | CRM **80/12**, Web **15/8** | CRM-G29 y WEB-G14 permanecen FAIL en esos HEADs. |

Se mantuvieron las reglas ESLint y la cobertura existente. Los snapshots
combinados se formaron por `git archive` más `git apply` en /tmp y no se
publicaron. La UI probada ejecutó el build real con HTTP simulado por
Playwright y egress externo bloqueado. Esa simulación no acredita L3.
