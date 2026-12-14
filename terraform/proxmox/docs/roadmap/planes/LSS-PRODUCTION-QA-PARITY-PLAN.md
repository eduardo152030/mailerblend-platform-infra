# LSS · Recuperación de n8n y paridad funcional en CT637

4 de diciembre de 2026 (Europe/Madrid). Fase 7 del roadmap central,
Wave 4 de LSS. Candidato local IN PROGRESS, aceptación integrada BLOCKED.
Seguimiento [#217][217], [#218][218] y [#219][219]. [PR #295](https://github.com/eduardo152030/mailerblend-platform-infra/pull/295). Rama
`feat/lss-production-qa-parity`, worktree
`/tmp/mailerblend-platform-infra-lss-production-qa-parity`. Base de la
ronda implementation `a657ad06e198aeb6ea2dbc73aa44337cfc54aca9`.

## Línea base y alcance

| Componente | Referencia de producción | QA actual | Diferencia | Acción | Responsable |
| --- | --- | --- | --- | --- | --- |
| n8n | CT619, 11 workflows, 7 archivados, ninguno activo, 0 ejecuciones | CT637, 0 workflows y 0 ejecuciones | MISSING IN QA | Recuperar grafo, adaptar pasos y validar manualmente | Codex |
| CRM UI | CT618, módulo LinkedIn Sourcing con dashboard, pipeline, configuración y detalle | Ruta directa HTTP 200, acceso autenticado pendiente | OWNED BY KIMI | Validar visibilidad y aprobación con el workspace del PR #293 | Kimi y Codex |
| API y PostgreSQL | Servicios activos, importación y lead PATCH históricos | Existen servicio de importación y QA aislado. #199 y Gate E siguen abiertos | BLOCKING FIRST WORKFLOW | Aceptar el PR #289 y verificar la imagen QA que lo incluye antes de conectar persistencia y probar replay | Kimi y Codex |
| Worker y Redis | CT620, Signals Worker, navegador legado y Redis | Signals Worker aislado con proveedor Places sintético | QA IMPROVEMENT | Vincular credencial QA y ejecutar el contrato de enriquecimiento | Codex |
| Packs y base de conocimiento | Contexto de KB por pack y render de plantilla. Scoring histórico por heurísticas | GUARDIAN, MOTOR y FORTALEZA en el fixture. Configuración de negocio y scores aprobados pendientes | BLOCKING FIRST WORKFLOW | Reconciliar #197, #198, #225, #239 y verificar lectura autorizada de KB | Kimi, PO y Codex |
| IA | Los tipos de nodo de los 11 workflows no muestran proveedores de LLM. El histórico usa render de plantilla | Proveedor, modelo y prompt sin evidencia de ejecución | MISSING IN QA | Mantener calificación sin decidir y validar un futuro contrato de IA aprobado | Codex |
| Outreach | Nodos históricos de navegador e invitación automática | Flujo manual de investigación | UNSAFE TO REPLICATE | Conservar únicamente metadatos de procedencia | Codex |
| Acceso | CRM productivo según las referencias del PO | Tres listeners loopback HTTP 200. n8n sin cuenta configurada ni credenciales | BLOCKING FIRST WORKFLOW | Verificar clave SSH del CT, habilitar la cuenta QA aprobada y vincular token sintético del worker | PO y Codex |

La línea base reutiliza el checkpoint del 04/12 de EXECUTIVE-STATUS del
worktree de Wave 1, el [inventario histórico](../../projects/linkedin-stealth-sourcing/WORKFLOW-AUDIT.md)
y una consulta de PostgreSQL con `default_transaction_read_only=on`.
GitHub confirmó abiertos los PR #286, #287, #288, #289, #293 y #294. Se
inspeccionaron contenedores, grafos n8n y listeners con SSH estricto al
PVE. El HTTP 200 de la ruta CRM acredita el servidor y la ruta de entrada.
La identidad productiva sigue el [runbook de CT639](../../runbooks/INFRA-AUTH.md)
y el proyecto QA conserva su identidad sintética bajo la
[regla de CT637](../../runbooks/CT637-SHARED-QA.md).

## Recuperación y candidato local

Los [grafos históricos](../../../services/infra-sistenovo-qa/lss/workflows/ct619-historical-graphs.json)
conservan nombre, ID, estado, versión de cada nodo y conexiones de
`1lbacmAUQ2Hne7Fc` y `4C4d7KFmUd5md3J5`. El resto del inventario
coincide con la auditoría histórica. Las variantes Search & Import
pertenecen al contrato legado. Los otros dos 3 PACKS son duplicados sin
ejecuciones. Health Check y Health Check SIMPLE son auxiliares. EVA
pertenece a otro flujo de Telegram.

El [candidato](../../../services/infra-sistenovo-qa/lss/workflows/commercial-discovery-qa.json)
reutiliza el contexto de búsqueda y el paso Places del histórico con disparo
manual, fixture sintética y worker QA. El pack GUARDIAN de la fixture
identifica el contexto de búsqueda. El candidato conserva el hash y la
procedencia del resultado, deja la calificación pendiente y falla ante
errores HTTP o una respuesta incompatible. El candidato todavía no tiene
ID en QA. El contrato de importación, la persistencia, la recomendación y
el borrador comercial siguen pendientes.

## Operación y aceptación pendiente

- Los listeners en CT637 responden en `127.0.0.1:15679/n8n/` (n8n),
  `127.0.0.1:18097/linkedin-sourcing` (CRM) y `127.0.0.1:18098/` (Mailpit).
  El acceso directo desde este cliente fue rechazado por falta de una clave
  conocida de CT637. Tras verificar y registrar la clave con el propietario,
  usar el acceso administrativo aprobado y reenviar esos tres puertos
  locales a sus homólogos loopback del CT mediante SSH estricto.
- Abrir n8n con la cuenta QA aprobada una vez configurada. Importar el
  candidato en una ventana coordinada. En **Enrich with Places**, vincular
  una credencial Header Auth dedicada con cabecera `X-Enrichment-Token`
  y el token sintético aprobado del worker. Mantener el flujo inactivo
  y pulsar **Execute workflow**. Inspeccionar **Prepare Review Evidence**
  para la fixture `synthetic-guardian`.
- Tras integrar los contratos pendientes, usar los escenarios de la
  [matriz de aceptación LSS](../../projects/linkedin-stealth-sourcing/PRODUCTION-ACCEPTANCE-MATRIX.md)
  para registrar ID de ejecución, lead persistido y visible, replay
  idempotente, fallos de worker e IA, revisión humana y cero outreach.
  Coordinar la ventana con Wave 1, usar el lock aplicable y comparar el
  estado de Sistenovo QA y monitorización antes y después.
- Mailpit permanece como destino de pruebas SMTP de CT637 según el
  [contrato CT632](../../runbooks/INFRA-MAIL.md). El candidato no usa SMTP.

[217]: https://github.com/eduardo152030/mailerblend-platform-infra/issues/217
[218]: https://github.com/eduardo152030/mailerblend-platform-infra/issues/218
[219]: https://github.com/eduardo152030/mailerblend-platform-infra/issues/219

## Checkpoint operativo para Kimi

Ronda operativa del 04/12/2026. SHA inicial
`b93b1f103cfd5c82ed326b14b77beaed7133b28f`. Main remoto
`a657ad06e198aeb6ea2dbc73aa44337cfc54aca9`. PR de aplicación abiertos
#286, #287, #288, #289, #293 y #294. CRM UI/API desplegados con etiqueta
OCI `9a803d57d057d8716a65fa79aafcdf66642527c6`. n8n 2.8.3.

### Acceso privado verificado

Desde una estación con acceso administrativo al PVE y clave autorizada en
CT637, obtener la clave pública desde el canal administrativo previamente
verificado. Comparar su huella ED25519 con
`SHA256:aXMgKGX4utwjlRTH0M9BanTyj50Ohwi9n8TNsIsKw5Y`. Ejecutar el
túnel en otra terminal y mantenerlo abierto.

```bash
lss_known_hosts=$(mktemp)
ssh -o StrictHostKeyChecking=yes -o BatchMode=yes pve \
  'pct exec 637 -- cat /etc/ssh/ssh_host_ed25519_key.pub' \
  | awk '$1 == "ssh-ed25519" { print "192.168.1.74", $1, $2 }' > "$lss_known_hosts"
ssh-keygen -lf "$lss_known_hosts"
ssh -NT -o StrictHostKeyChecking=yes -o BatchMode=yes \
  -o UserKnownHostsFile="$lss_known_hosts" -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:18097:127.0.0.1:18097 \
  -L 127.0.0.1:15679:127.0.0.1:15679 \
  -L 127.0.0.1:18098:127.0.0.1:18098 root@192.168.1.74
```

- CRM `http://127.0.0.1:18097/linkedin-sourcing`. La revisión desplegada
  carga las pestañas, pero su Nginx de preview devuelve 503 en `/_svc/`.
  La identidad `lss-review@example.test` tiene permiso
  `linkedin_sourcing:viewer`. La credencial se recupera mediante un
  operador autorizado desde `/opt/lss-qa/lss-review-identity.json` (0600)
  hacia el gestor de secretos aprobado. La prueba directa de GoTrue
  confirmó login HTTP 200 y el API respondió leads 200, dashboard 500
  y knowledge-base 500 con token. Las tres rutas devolvieron 401 sin token.
  Kimi debe integrar el frontend autenticado y los contratos Dashboard y KB.
- n8n `http://127.0.0.1:15679/n8n/`. Verificado en Chromium hasta
  `/n8n/setup`. El propietario elige los datos de su cuenta dedicada en
  **Set up owner account**. El router corregido elimina el prefijo
  `/n8n/` al reenviar al upstream, donde n8n sirve los recursos.
- Mailpit `http://127.0.0.1:18098/`.
- Rollback del router aislado con el backup
  `/opt/lss-qa/router.conf.pre-parity.ytygkw`. Restaurar los bytes en
  el archivo montado conservando el inode bajo el lock
  `/tmp/lss-qa-heavy.lock`, ejecutar `nginx -t` y recargar solo
  `lss-integrated-qa-router-1`. Revalidar recursos y servicios estables.

### Paridad en navegador

| Pantalla o función | Producción | QA | Equivalente | Diferencia | Acción |
| --- | --- | --- | --- | --- | --- |
| Navegación LSS | Dashboard, Leads Pipeline, Configuración | Las tres pestañas abren | Sí, navegación | FUNCTIONAL MATCH | Mantener cobertura |
| Dashboard | Contadores de leads, invitaciones, conversaciones, reuniones y conversiones | Backend preview 503 en navegador | Bloqueado | AUTHENTICATION OR ROUTING DEFECT | Frontend autenticado y API compatible |
| Desglose de packs y estado | Tres packs, sin clasificar y distribución visibles | Dashboard sin datos accesibles | Bloqueado | PENDING KIMI APPLICATION DEPLOYMENT | Validar con fixture y API |
| Leads Pipeline | Pipeline del módulo existente | Error al cargar en navegador | Bloqueado | AUTHENTICATION OR ROUTING DEFECT | Revalidar sesión y ruta API |
| Configuración | Configuración comercial existente | Pestañas visibles. KB HTTP 503 en navegador | Bloqueado | AUTHENTICATION OR ROUTING DEFECT | Validar KB y permisos con candidato revisado |

Resultado funcional de las cinco filas: 1 PASS, 0 FAIL, 4 BLOCKED.
Capturas locales sanitizadas en `/tmp/lss-qa-dashboard.png`,
`/tmp/lss-qa-leads.png` y `/tmp/lss-qa-configuración.png`.

### Identidad central y propuesta HTTPS

CT639 ejecuta GoTrue v2.197.0. CT109 sirve las rutas productivas del CRM
`/auth/v1/` desde CT639. El contrato de CRMAPI fija issuer, audience
`authenticated` y HS256. Los tokens del mismo issuer y clave pueden
validarse en cualquier consumidor configurado con esa misma confianza.
El proyecto LSS QA mantiene su propia clave/sesión, issuer y permisos.
El contrato de CT639 no ofrece discovery OIDC o JWKS por rutas aprobadas.
n8n QA anuncia OIDC deshabilitado. Su integración requiere edición
Enterprise y un IdP de discovery compatible según la
[documentación de n8n](https://docs.n8n.io/user-management/oidc/setup/).
La identidad sintética aprovisionada usa únicamente la API privada de
GoTrue del proyecto LSS.

DNS resolvió `qa-crm.mailerblend.com` y `qa-web.mailerblend.com` a
`192.168.1.71`. CT109 tiene vhosts de Sistenovo QA con allowlist LAN y
certificado wildcard vigente inspeccionado. Los nombres propuestos
`qa-lss.mailerblend.com` y `qa-n8n.mailerblend.com` no resolvieron.
La propuesta de despliegue usa dos registros privados en el mecanismo
DNS existente hacia CT109 y dos vhosts nuevos con la misma política LAN.
El [configuración de vhosts CT109](../../../services/infra-sistenovo-qa/lss/private-https/ct109.conf)
reserva sus includes para upstreams dedicados y requiere resolverlos antes
de cualquier apply. El upstream debe ser un listener TLS dedicado a LSS en CT637,
con certificado validado por CT109 y firewall que solo permita CT109.
El router CRM debe publicar únicamente las operaciones de login de la
UI, con rechazo explícito a `/auth/v1/admin/`, y enrutar `/_svc/`
al API autenticado. n8n requiere actualizar su URL externa una vez
acordado el nombre y conservar WebSocket y `/n8n/`. El listener, los
vhosts, los records Route 53 y cualquier cambio de issuer requieren
autorización específica antes de aplicar. El túnel sigue operativo.

### IA y aceptación

CT630 publica un servicio interno llama.cpp con API key y controles de
memoria. Es un candidato de integración sujeto a aprobación de modelo,
ruta de red desde QA, credencial dedicada, límite de salida y coste.
El proyecto QA mantiene su red interna. Los prompts de
[investigación](../../../services/infra-sistenovo-qa/lss/workflows/prompts/research-qualification.md)
y [borrador](../../../services/infra-sistenovo-qa/lss/workflows/prompts/commercial-draft.md)
quedan preparados para el futuro contrato estructurado. Toda salida debe
validarse contra la evidencia y configuración aprobada antes de persistir.
La aceptación de LLM real y del mock de IA permanece pendiente.

### Ejecución y siguiente integración

- Hito 1, ejecución real por CLI **PASS**. Workflow inactivo
  `LssCommercialQa1`, ejecución n8n `1` en modo `cli`, seis nodos
  completados. La credencial cifrada **LSS QA Signals Worker** usa
  `X-Enrichment-Token` del fichero protegido del candidato. Fixture
  `lss-synthetic-v1/synthetic-guardian`, mock Places
  `synthetic-place-001`, hash `026a080ea29b1872`, calificación
  `PENDING`, cero intentos externos nuevos. Queda la prueba manual
  autenticada en el editor. Tras el alta, abrir
  `http://127.0.0.1:15679/n8n/workflow/LssCommercialQa1` y pulsar
  **Execute workflow**. El flujo ya está importado en el proyecto
  personal de la instancia. Conservar su estado inactivo.
- Si se requiere CLI de nuevo, usar `n8n execute --id=LssCommercialQa1`
  con `N8N_RUNNERS_BROKER_PORT=5680` solo en ese proceso. El broker del
  editor usa 5679 y permanece operativo. Guardar evidencia saneada.
- Hito 2 **BLOCKED**. El CRM directo registró `UndefinedTableError` para
  `linkedin_outcomes` y `linkedin_knowledge_base`. El servicio de
  importación del PR #289 exige `POST /v1/linkedin-sourcing/leads/import/service`,
  `X-LinkedIn-Import-Token` e `Idempotency-Key`. Verificar migración 30 e
  imagen revisada con Kimi. Mantener la misma clave para replay exacto,
  `auto_classify: false`, y validar persistencia de procedencia,
  visibilidad y cero duplicados antes de aceptar. ID de lead pendiente.
- Hito 3 **BLOCKED**. Proveedor candidato interno CT630 llama.cpp, con
  alias `qwen3.6-35b` y `gemma-4-26b` verificados y un solo modelo
  grande residente. Health HTTP 200 sin inferencia.
  Selección de modelo, contrato estructurado y permiso de acceso QA
  siguen pendientes. La ejecución 1 usa mock Places y `analysis.mode=NONE`.
- El CI de la base ya falla en la comprobación de frescura de
  `inventory/generated/lxc-notes.json`. La ronda no altera el inventario.
  18 pruebas compartidas de QA, check de diff y verificación real de Nginx
  y navegador ejecutados. Revisión independiente de #295 pendiente.

[Esquema de salida](../../../services/infra-sistenovo-qa/lss/workflows/prompts/output.schema.json)
y [fixture de evidencia insuficiente](../../../services/infra-sistenovo-qa/lss/workflows/prompts/insufficient-evidence.synthetic.json)
validados localmente con JSON Schema Draft 7. Una salida con acción `send`
o pack fuera del enum se rechaza. Antes de integrar el esquema al workflow,
el consumidor debe verificar referencias, disponibilidad del pack en la
configuración aprobada y trazabilidad de cada afirmación. Esta prueba local
no añade un nodo de IA a la ejecución 1.

## Ronda de HTTPS permanente e inferencia local

Base de la ronda `443423e68eda39e830fa6e141bca80e65264e93c`. Fase 7,
Wave 4 de LSS. El propietario aprobó los nombres privados
`qa-lss.mailerblend.com` y `qa-n8n.mailerblend.com`, GoTrue propio y
autenticación nativa n8n. La [implementación versionada](../../../services/infra-sistenovo-qa/lss/private-https/README.md)
incluye overlay Compose, Nginx CT109 y CT637, nft y lotes Route 53 de
alta y reversión. Pasaron en los hosts de destino `docker compose config
--quiet`, `nft -c` y `nginx -t` aislado con certificados de prueba en
CT637 y validación de sintaxis en CT109. No se cargaron las configuraciones.
Quedan pendientes la revisión del SHA corregido, el alta inicial de
n8n por el propietario mediante loopback, el material TLS dedicado y
la ventana con Kimi. El propietario autorizó los dos CREATE descritos
conforme a la regla 12 una vez satisfechos los controles de revisión y TLS. CT103 confirmó el perfil CLI `default`,
cuenta `321875578069` y zona pública global `mailerblend.com`
`Z03441451AKGUYYSZDKVX`, con permisos de lectura comprobados.
El cambio AWS se limita a dos CREATE de registros A de TTL 300 hacia
`192.168.1.71` en la zona existente. No solicita zona ni otro recurso.
Ambos nombres nuevos estaban libres en Route 53. Los registros públicos
existentes `qa-crm` y `qa-web` son A simples TTL 300 a
`79.156.8.245`; en LAN se observó resolución a `192.168.1.71`.
El lote propuesto usa el destino privado de CT109 y publica los nombres
y su IP RFC1918 en la zona pública. La ACL de CT109 restringe el acceso
a la LAN. El coste incremental depende del volumen de consultas.

CT630 confirmado en `192.168.1.67:8080`. La prueba de loopback a
`GET /v1/models` dio 401 anónimo, 200 autenticado. Gemma estaba en
`sleeping`, Qwen en `unloaded`, PVE tenía 21,34 GiB disponibles
(mínimo operativo 21 GiB antes de cada carga). El comparador
[compare.py](../../../services/infra-sistenovo-qa/lss/inference/compare.py)
prepara una petición sintética idéntica por modelo, máximo 384 tokens,
sin herramientas. La prueba local con transporte simulado confirmó
peticiones equivalentes y rechazo de referencias, packs o claims
ajenos. En ventana coordinada, ejecutar una vez por modelo con el
transporte loopback cifrado y recoger CPU, memoria, swap y latencia
bajo los controles de [CT630](../../../services/infra-llm/README.md).
Revisar manualmente hechos, referencias, afirmaciones, propuesta y
español antes de seleccionar. No se ha cargado un modelo en esta ronda.

La ruta de inferencia propuesta permite únicamente
`POST /v1/chat/completions` desde n8n LSS, mediante un relay autenticado
con cifrado hasta CT630 y credencial QA independiente. El propietario autorizó preparar el destino lógico
`192.168.1.67:8080` y esa única operación. Quedan por revisar
el transporte concreto, la validación del cliente y el límite de una
solicitud activa. La autorización del endpoint no aplica reglas live. La API nativa de CT630
escucha HTTP y su clave actual no debe cruzar la LAN en claro ni copiarse
al workflow. El relay deberá rechazar otras rutas, destinos y conexiones.
Las reglas de salida siguen pendientes de autorización exacta.

Kimi: la revisión desplegada todavía es
`9a803d57d057d8716a65fa79aafcdf66642527c6`. El frontend responde 503 en
`/_svc/`, faltan `linkedin_outcomes` y `linkedin_knowledge_base`,
y el PR #289 sigue abierto. La prueba final exige la revisión y migración
correctas, contrato de importación verificado, lead visible y replay.
El último workflow válido sigue siendo `LssCommercialQa1`, ejecución CLI
`1`. Falta el alta nativa del propietario para la ejecución de editor.
El fallo heredado de CI por inventario generado está cubierto por #296,
abierto al verificar la base. No se replica el cambio en este PR.

La revisión independiente inicial solicitó cambios en
`92b6e671ec2313679a3d96ce71e85c20707001a4`. La revisión señaló el riesgo
de alta abierta en n8n, registro de enlaces de recuperación, rutas
insensibles a mayúsculas, preservación del overlay y validación de
borradores. La remediación exige alta previa en loopback y deniega el
POST de alta por HTTPS. Protege logs de recuperación en ambos saltos,
limita rutas de ejecución externas, conserva el overlay en lifecycle y
exige un alias real y borrador nulo en la fixture Places insuficiente.
La activación HTTPS y la comprobación que retira temporalmente nft
usan el mismo lock para evitar una ventana sin ACL. Pasaron 20
pruebas locales. El resultado histórico de esa ronda se cerró con el
SHA revisado que consta en la activación siguiente.

## Activación privada HTTPS

4 de diciembre de 2026, Europe/Madrid. Ronda `ops/lss-https-activation`,
worktree `/tmp/mailerblend-platform-infra-lss-https-activation`.
[PR #297](https://github.com/eduardo152030/mailerblend-platform-infra/pull/297). Base de implementación
`4ab19bfeefb89499c0e734747d6501bef64db5a8`. Fase 7 · Wave 4.
El PR #296 quedó integrado en `ba8d89e785b0e764b4b7af4e282b7d37e734bc27`;
la frescura de inventario pasó. El propietario autorizó el SHA exacto
`5875802256a54b87896e0bf01c7076804aed5648` de #295 y se integró con
los tres checks aprobados. [Revisión independiente](https://github.com/eduardo152030/mailerblend-platform-infra/pull/295#issuecomment-7419003281).

- TLS en CT637 usa CA dedicada y SAN de los dos nombres. El certificado
  vence el 04/03/2027. CT109 recibió solo la CA pública en
  `/etc/nginx/lss-qa/upstream-ca.pem`. Las claves residen fuera de Git
  en los directorios protegidos `/opt/lss-qa/private-https/tls` y
  `/opt/lss-qa/private-https/ca`. La huella SHA256 de la hoja es
  `E2:6C:47:8C:74:52:6E:00:3F:D3:B9:63:10:1E:D1:95:9A:98:75:69:EC:9F:19:BD:82:10:DB:55:18:14:88:51`.
- El overlay LSS se aplicó bajo el lock de CT637. El recibo
  `/opt/lss-qa/private-https/deploy.IzGP9J` contiene la regla anterior
  y la comprobación de identidades. La conexión al upstream
  `192.168.1.74:18497` solo se permitió desde CT109 en la prueba
  realizada. Los IDs de Sistenovo QA y monitorización coincidieron
  antes y después. Los sitios estables devolvieron 200 y 401,
  respectivamente.
- Route 53 se modificó desde CT103 mediante el lote de dos CREATE
  autorizado. Cambio `C04915573N8IK9GRO7NQ0` en estado `INSYNC`. Los
  nombres `qa-lss.mailerblend.com` y `qa-n8n.mailerblend.com`
  resuelven desde la LAN a CT109 y retornan HTTP 200 con TLS verificado.
  El [runbook de reversión](../../../services/infra-sistenovo-qa/lss/private-https/README.md)
  sigue siendo el procedimiento aplicable. La reversión DNS requiere
  permiso independiente.
- El alta nativa de n8n 2.8.3 se hizo en el endpoint del editor desde
  loopback, con suscripción opcional desactivada. Usuario
  `lss-n8n-owner@example.test`. Contraseña única generada y conservada
  en `/opt/lss-qa/n8n-owner-identity.json`, propietario root, modo 0600.
  Recuperación mediante operador autorizado de CT637 hacia el gestor
  aprobado, sin logs ni chat. Chromium en CT637 inició sesión y abrió
  el workflow por la URL HTTPS definitiva.
- La prevalidación para Gemma se detuvo con 21.913.964 KiB libres en
  PVE, por debajo de los 22.020.096 KiB exigidos antes de cargar un
  modelo. No hubo llamada de inferencia en ese intento. La ruta CT637
  hacia CT630 sigue sin activar.
- Chromium autenticado verificó el token nativo de GoTrue por HTTPS
  (200). El API publicado devolvió 200 para Leads y 500 para Dashboard
  y Knowledge Base. La UI desplegada sigue en `9a803d57`. Los
  cambios de Kimi y #289 siguen siendo dependencias antes de aceptar
  persistencia, visibilidad y replay. El botón del editor n8n inició
  la ejecución manual `2`, que quedó en `crashed` tras un timeout
  de conexiones de PostgreSQL. Se recreó solo n8n bajo el lock,
  desactivando diagnósticos y ampliando el pool de 2 a 4. Backup del
  overlay anterior en `/opt/lss-qa/private-https/n8n-pool.VD4nL5.before`.
- El editor HTTPS ejecutó `LssCommercialQa1`, ejecución `3` en modo
  `manual`, estado `success`, seis nodos. Fixture `synthetic-guardian`,
  Places `synthetic-place-001`, hash `026a080ea29b1872`, calificación
  `PENDING`, cero incremento del contador de acciones externas.
  Workflow inactivo para automatización. No hay lead CRM ni replay
  aceptado, a falta del contrato desplegado por Kimi.
- Gemma CT630 por loopback, respuesta real validada en 250,521 s,
  642 tokens de entrada y 238 de salida, 3,386 tokens/s de generación
  según el servidor. Citó el registro sintético de 42 reseñas y 4,8,
  separó una hipótesis condicional y dejó pack y borrador nulos. Memoria
  al final 18.637.852.672 bytes y swap 123.887.616 bytes. La comparación
  detuvo Qwen al inicio con 20.881.280 KiB disponibles. Verificados los
  dos slots Gemma inactivos, se descargó únicamente ese modelo y Qwen
  inició con 24.662.716 KiB libres, por encima de la guarda.
- [Coordinación con Kimi en #289](https://github.com/eduardo152030/mailerblend-platform-infra/pull/289#issuecomment-7419380489).
  El contrato actualizado especifica actor `service:linkedin-import`,
  endpoint interno `POST /v1/linkedin-sourcing/leads/import/service`
  y una clave fija por ejecución lógica. Falta su imagen y migración 30
  desplegadas. El fallo ci de #289 se sigue reproduciendo por la base
  anterior a #296 y se comunicó en el PR. No se modificó esa rama.
- El host CT637 alcanza el listener SSH existente de CT630 y la clave
  ED25519 de CT630 se verificó por PVE y por SSH estricto. Para la
  conexión posterior de n8n se propone un reenvío persistente a socket
  Unix entre hosts, con identidad SSH de servicio restringida al relay
  loopback y sin acceso shell. El relay deberá aceptar únicamente POST
  de completions, validar la credencial LSS dedicada y usar la clave
  de llama.cpp dentro de CT630. El workflow permanece en la red
  backend aislada hasta validar ese contrato, concurrencia uno,
  controles negativos y reversión. No se habilitó salida de contenedores
  ni se compartió la clave de CT630.
- Qwen CT630 por loopback, respuesta real validada en 242,924 s,
  646 tokens de entrada y 249 de salida, 2,893 tokens/s de generación.
  Citó el mismo registro sintético y separó la conjetura de marketing
  local de los hechos. Pack y borrador nulos. Memoria al final
  19.339.132.928 bytes y swap 96.346.112 bytes. Sin OOM observado.
  Se liberó Qwen al comprobar que sus slots ya estaban inactivos.
- Para esta fixture se elige provisionalmente `gemma-4-26b`. Ambos
  modelos entregaron JSON válido y mantuvieron los hechos, referencias
  y calificación pendiente. Gemma formuló una hipótesis más acotada,
  generó más tokens/s y terminó con menos memoria en CT630. Qwen
  tardó 7,597 s menos de extremo a extremo en esta única comparación,
  con carga fría variable. El menor uso de memoria y el contenido
  más contenido favorecen Gemma para continuar el ensayo. Esta
  selección se limita a la prueba local. n8n todavía no invoca CT630.

## Ronda de coordinación QA / PROD Functional Parity (2026-12-13)

13 de diciembre de 2026 (Europe/Madrid). Fase 7 del roadmap central.
Issue de coordinación [#416](https://github.com/eduardo152030/mailerblend-platform-infra/issues/416)
(Part of #173; Related #179, #234, #239, #240). Rama
`ops/qa-functional-parity-lss`, worktree
`/home/jainer/work/mailerblend-platform-infra-qa-functional-parity`.
SHA base y de inicio de ronda: `26c6332bb9fe7fbb1232c6735809518dbb9d66e0`.
Reserva de coordinación `platform-infra:qa-functional-parity-lss-coordination`
registrada con identidad `kimi` (generación 1).

### Decisión del Product Owner registrada

CT637 debe ser una copia funcional de producción para `linkedin_stealth_sourcing`,
no un entorno compuesto únicamente por workflows sintéticos. Para una misma
versión funcional, QA y PROD deben compartir nombres de workflows (sin sufijos
`QA`, `TEST`, `PROD` ni `Integrated QA`), identidad lógica, nodos, conexiones,
lógica de negocio, versiones de componentes, contratos API y esquemas de datos.
Las credenciales, datos, endpoints, destinos de notificaciones, webhooks y
configuración permanecen aislados por entorno. Se mantienen las guardas de
ADR-003 (investigación asistida por IA y ejecución comercial humana; cero
automatización de invitaciones o mensajes en LinkedIn), producción en solo
lectura, QA lock obligatorio en CT637 y prohibición de borrar workflows
históricos o copiar secretos productivos.

### Equipo y división del trabajo

- **KIMI_MOONSHOT_AI (`kimi`):** coordinación principal, supervisión de MCA con
  launcher oficial (`launch-mca-run.sh` + `wait-mca.sh --background`), gestión
  de issues, Outline y cierre EVA. La coordinación usa exclusivamente la
  identidad `kimi` en `mailerblend/platform-infra` y GitHub, tras la denegación
  de acceso de Codex en `mailerblend/linkedin-sourcing`.
- **MCA (`mca` / `mac-ai`):** ejecutor de Workstream A (inventario y baseline
  read-only CT619/CT637), Workstream C (importación QA inactiva, aislada y bajo
  QA lock), actualización de Outline como Content Agent y notificación EVA con
  `--agent mac-ai` (`DELIVERED`).
- **Codex:** revisión de Workstream B (mecanismos de exportación, versionado,
  importación, promoción QA → PROD, idempotencia, rollback y revisión
  independiente de los cambios de MCA). Handoff `READY` en AI-Memory
  `workstreams/qa-functional-parity/codex-workstream-b.md`.

### Estado de ejecución de la ronda

- **Workstream A — Ronda 1a (`20261213T140955Z-00c46a72abb7`):** `EXITED` con
  `agent_exit_code=1` por `CompactionTruncatedError` durante el descubrimiento
  amplio (registrado en `failures/qa-parity-lss-run1-compaction.md`). Antes del
  corte verificó en solo lectura que CT619 y CT637 están `running`, que n8n
  2.8.3 usa el mismo digest `sha256:53004142b0e9…` en CT619, LSS QA y Agent
  Notifications QA, y que `/tmp/lss-qa-heavy.lock` está libre. Gotcha
  verificado: el `$HOME` sandbox de MCA exige `-o
  UserKnownHostsFile=/home/jainer/.ssh/known_hosts` explícito y `psql` debe
  usar `$POSTGRES_USER`/`$POSTGRES_DB` del contenedor.
- **Workstream A + descubrimiento B — Ronda 1b:** `IN PROGRESS` con hechos y
  SQL acotado inline, salida redirigida a
  `docs/projects/linkedin-stealth-sourcing/evidence/qa-functional-parity-2026-12-13/`.
- **Workstream C, Outline y EVA:** pendientes del resultado verificado de 1b.
- **Notificaciones Telegram (opt-in solicitado por el PO):** eventos de cierre
  (`TASK_COMPLETED`/`TASK_FAILED`/`TASK_BLOCKED`), detalle `summary`, sin
  periodicidad, entrega `DELIVERED` obligatoria por MCA (`mac-ai`).

### Actualización de Codex · #416 · 13 de diciembre de 2026

Inicio de implementación tras sincronización `ea53f5a810cb601fdeae4d63456d142705a609ca`.
Acceso CT640 restablecido tras #417. Handoff compartido `01a26fd8-78fc-7e00-adc8-1ac8386794ed`.
El PO seleccionó Research como siguiente candidata y reservó el histórico para
comparación aislada. El contacto es manual. Se autorizó la ventana manual
temporal CT637–CT630 y su cierre tras drenaje.

Inventario SQL en transacción de lectura sobre workflow_entity. Los prefijos
son versiones de editor. Solo EVA tiene versión publicada en CT619.

| CT619 | ID y versión | Estado | CT637 |
|---|---|---|---|
| Search & Import | 6LfQZcdmgGZlvMV9 f4ad4569, VUgMxma2MzEgHE6g aba9c23c | archivados | históricos |
| Search & Import (FIXED) | 6lleHw1NpjRyvSbY 402176d1 | archivado | histórico |
| Search & Invite (OPTIMIZED) | GdGq0Me9pqFPEqWk e27a5837 | archivado | histórico |
| 3 PACKS, 38 nodos | b25FRkdahggQtnuW 696ac2b7, wezH45QWFXjqC3ep 082106c8 | inactivos | sin importar |
| 3 PACKS, 42 nodos | 1lbacmAUQ2Hne7Fc edf29517 | inactivo, ID de #295, incluye Send Invite | referencia aislada en Git |
| Lead Enrichment | 4C4d7KFmUd5md3J5 dba25f2f | archivado | referencia #295 |
| AI Agent Notifications - EVA Telegram | N9OljCbcROqlr1Ra 12f9417d | activo | 6Zpi872U7hRnB7Lk activo en instancia separada, destino agent-api |
| EVA - Telegram Human Reminders | I5ZFvl8PWNBxQorw 7daef5fc | inactivo | falta destino Telegram de prueba |
| Health Check / SIMPLE | qAnooe37jJj73Bu0 ef485d69, Nvt9mlRzuz33Ldu6 c4036504 | archivados | históricos |

[Research #308](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173#issuecomment-7440035459)
restauró el grafo de 11 nodos. Se conservaron LssCrmImportQa1 y LssCommercialQa1.
Se recuperó la versión de 14 nodos con bindings por rol e identidad de prueba
propia para evitar reutilizar las claves de la ejecución 9. El origen sigue
siendo sintético GUARDIAN. La validación exige el proveedor QA_PLACES_MOCK.

Artefacto [Research](../../../services/infra-sistenovo-qa/lss/workflows/commercial-discovery-research.json)
de fca27de3, SHA-256 `3488fbc60d59cfe3ed22fc9ce7a9b4d6a2ed63d2a946456907e6ffcca38ce3ef`.
En CT637 pasar sus bytes por stdin al [importador](../../../services/infra-sistenovo-qa/lss/apply_research_workflow.py)
con --sha256 y el digest aprobado. Añadir --apply para crear bajo lock.
Lectura posterior y segunda aplicación UNCHANGED. Abrir
[Research](https://qa-n8n.mailerblend.com/n8n/workflow/LssResearch416v1)
con la cuenta QA existente. Mantener inactivo. Solo ejecutar en una ventana
autorizada y disponible. Verificar el recibo final y la evidencia HYPOTHESIS
en CRM. La reversión de esta alta consiste en archivar únicamente
LssResearch416v1 bajo lock y conservar los dos workflows anteriores.
El importador rechaza sobrescribir versiones diferentes. Sigue pendiente
la promoción productiva de Research con datos y proveedores por entorno.

## Paridad de n8n y ensayo Research · 13 de diciembre de 2026

El Product Owner eligió Research como siguiente candidata. El contacto comercial sigue siendo manual. El histórico de 42 nodos contiene Send Invite y se conserva para comparación aislada. Para cada versión se exige un único artefacto con nombre y lógica comunes y configuración aislada por entorno.

CT619 contiene doce workflows, siete archivados. Las tres variantes de 3 PACKS están inactivas. Lead Enrichment está archivado. EVA está activa en una instancia QA separada. Human Reminders sigue pendiente de destino aislado.

En [n8n QA](https://qa-n8n.mailerblend.com/n8n/workflow/LssResearch416v1) abre Executions y selecciona la ejecución 10. Los 14 nodos procesaron GUARDIAN con datos sintéticos, Places simulado e inferencia real de Gemma. En [CRM QA](https://qa-lss.mailerblend.com/linkedin-sourcing) abre Leads Pipeline, busca LSS Research416 GUARDIAN y comprueba Research y evidencia. Deben figurar HYPOTHESIS, QA_PLACES_MOCK, gemma-4-26b y el lote asociado.

La ventana temporal se cerró tras drenar. Mantén el workflow inactivo. Una nueva ejecución requiere una ventana autorizada y entradas con identidad nueva. La candidata exige datos sintéticos y las claves de la ejecución 10 ya se consumieron. Quedan pendientes MOTOR, FORTALEZA, promoción y rollback verificados y revisión independiente. [Inventario y código del PR #419](https://github.com/eduardo152030/mailerblend-platform-infra/pull/419) · [Seguimiento #416](https://github.com/eduardo152030/mailerblend-platform-infra/issues/416).

[Outline rev. 9](https://infra-doc.mailerblend.com/doc/linkedin-stealth-sourcing-eNMGtV6f5c).
La lectura directa de execution_entity dio 10, success, CLI, workflow inactivo.
La consulta de linkedin_research_evidence confirmó la asociación del lote.
Admisión PVE 22.030.376 KiB. Tras agotar la espera del calentamiento, se
comprobó Gemma loaded y se conservó el límite original de la ventana.
Cierre con cero conexiones, socket inactivo y marca retirada. HTTP 200 para
ambos accesos. La verificación de frescura de CI exigió regenerar las notas
derivadas de CT640 tras #417. El cambio está aislado en 6dd8fe21.

## Pruebas manuales de Research y Human Reminders · 13 de diciembre de 2026

Versión lss-416.2 en CT637, [PR #419](https://github.com/eduardo152030/mailerblend-platform-infra/pull/419) y [seguimiento #416](https://github.com/eduardo152030/mailerblend-platform-infra/issues/416). Se conserva la ejecución histórica 10 con Gemma real. La prueba autónoma usa proveedores de prueba y registra el modelo research-mock-v1. La investigación es una hipótesis y el contacto comercial sigue siendo manual.

1. Abre [LSS — Commercial Discovery and Research](https://qa-n8n.mailerblend.com/n8n/workflow/LssResearch416v1) con tu cuenta QA. Mantén el workflow inactivo y pulsa Execute Workflow. Cada ejecución recorre GUARDIAN, MOTOR y FORTALEZA. No hace falta abrir CT630.
2. En [CRM QA](https://qa-lss.mailerblend.com/linkedin-sourcing), abre Leads Pipeline y busca LSS Research GUARDIAN, LSS Research MOTOR y LSS Research FORTALEZA. Comprueba respectivamente Clinica Sintetica Uno, Taller Sintetico Dos y Consultora Sintetica Tres. En Research y evidencia comprueba HYPOTHESIS, QA_PLACES_MOCK, el lote y la ejecución. Las ejecuciones nuevas conservan la identidad del lead y añaden evidencia por ejecución.
3. En [EVA - Telegram Human Reminders](https://qa-n8n.mailerblend.com/n8n/workflow/LssReminder416v1), pulsa Execute Workflow. El mensaje de prueba programa un recordatorio de un minuto. Confirma la respuesta isolated-inbox en Confirm Reminder y Send Reminder. Se utiliza una entrada manual de prueba y el destino Telegram simulado del entorno.

La ejecución 11 terminó correctamente y persistió los tres lotes con señales distintas. La prueba CLI de Human Reminders terminó con código 0 y el receptor registró dos entregas. Cero intentos de contacto externo en el contador del proveedor. Research restauró la versión anterior bajo bloqueo y se reaplicó con resultado UNCHANGED en el segundo pase. La migración 28–31 se ensayó con la base sintética en PostgreSQL y rollback. Producción permanece en la versión anterior. La inferencia real autónoma de los tres packs sigue pendiente del relay autorizado.

### Promoción y reversión de lss-416.2

Ronda incremental a partir de 9e9394bb, integración de #421 (409a5d76) y
main 3e0e4171. El [manifiesto](../../../services/infra-sistenovo-qa/lss/research-release.json)
fija las imágenes, los SQL y ambos grafos. Mantener el mismo JSON binario en
cada destino. El SHA de las imágenes API y UI corresponde a 5e9e017c. Las
capas QA de Signals Worker y mock se instalaron desde 617e11fb con
[release_providers.py](../../../services/infra-sistenovo-qa/lss/release_providers.py)
sobre sus dependencias locales fijadas. Reaplicación UNCHANGED. Conservar
la copia privada del env y las imágenes previas. En un checkout limpio de
esa revisión, preparar un directorio con release_providers.py, mock_provider.py
y signals_worker.py de infra-excraper/compose/signals. En CT637, ejecutar
el script con el SHA completo como único argumento. El script toma el lock,
verifica el destino, aplica solo los dos servicios y restaura el env ante fallo.

Verificar los hashes del manifiesto. Ensayar 28, 29, 30 y 31 por orden sobre
una copia compatible antes de cualquier intervención en CT618. El ensayo local
en lss-migration-rehearsal usó lss_test con una transacción de esquema privado,
fixture linkedin_wave1_base.sql y las cuatro migraciones sin sus delimitadores
externos. Se comprobaron linkedin_import_batches, linkedin_import_items,
linkedin_research_requests y linkedin_research_evidence y la ausencia del
esquema tras ROLLBACK. Falta validar los datos reales antes de una futura
migración autorizada, con copia restaurable y permisos del rol de aplicación.

El [importador](../../../services/infra-sistenovo-qa/lss/apply_research_workflow.py)
recibe el artefacto por stdin y --sha256 del manifiesto. Ejecutar primero sin
--apply y revisar el destino. En QA --packs acepta un subconjunto separado
por comas. --qa-e4b requiere --packs GUARDIAN y la ventana manual.
El perfil comercial privado para --production-profile contiene providers
con las claves definidas en QA, ENVIRONMENT PRODUCTION, SOURCE autorizado,
ANALYSIS_MODE LOCAL_INFERENCE, modelo y URLs HTTPS. El proveedor Discovery
devuelve exactamente un lead por pack con id, pack, source, full_name,
linkedin_url y company. La sección credentials asocia los marcadores de ID
del JSON con objetos id y name existentes en el destino. Requiere autorización
de producción aparte y --approve-production-sha256 idéntico. Retener el
artefacto validado y la configuración, sin reconstrucción. --apply actualiza
solo un destino inactivo y rechaza duplicados. Para revertir una actualización
usar la instantánea privada de ese entorno por stdin con --rollback --apply y
el SHA de BACKUP. Para revertir el alta, archivar la nueva identidad en n8n.
El ensayo de restauración obtuvo 2b5c85eb antes y después. Se conservaron los
históricos y las dos herramientas existentes. Los siete nodos originales de
Human Reminders se conservan en Git, con adaptación de entrada y credencial QA.
EVA Notifications se mantiene en su instancia QA dedicada.

MCA verificó el defecto Places y preparó ocho pruebas bajo supervisión Kimi
en primer plano. Codex añadió el contrato de perfiles y manifiesto. Diez
pruebas de publicación y trece de esquema superadas. Cierre solicitado por
EVA una sola vez, resumen sin periodicidad.


Revisión de c1b918a6 por Kimi. En baaca6c2 se reforzaron la validación de
URL, el fallo seguro ante cambio de identidad durante la recuperación,
el manejo de longitud HTTP inválida y el diagnóstico Docker. Solo se
reaplicó el proveedor simulado con --service mock-providers. Los dos
grafos conservan los hashes ensayados. Los recibos del contador en memoria
corresponden a la ejecución anterior a esa actualización.

## Inferencia real autónoma de los tres packs · 13 de diciembre de 2026

Estado de la entrega: **REAL_INFERENCE_E2E_PASS — READY_FOR_OWNER_TESTING**.
La paridad funcional completa sigue **QA_FUNCTIONAL_PARITY_BLOCKED** por las
diferencias vivas de componentes y esquema entre CT637 y producción.

- Autorización del PO: inferencia autónoma en QA para GUARDIAN, MOTOR y
  FORTALEZA con Gemma E4B, reutilizando apertura, disponibilidad, drenaje y
  cierre seguro. Se autorizó también el ingreso compartido de CT630 con
  backend en loopback y pruebas CT631/Cline. Producción permanece intacta.
- Cambios: el relay admite exactamente las tres fixtures sintéticas y
  `apply_research_workflow.py --qa-e4b` acepta los tres packs. Se añadieron
  `shared_ingress_server.py`, `lss-shared-ingress.service`,
  `llama-server-loopback.conf`, `install-map.json` y el despliegue versionado
  `scripts/lss-ct630-on-demand.py` con dry-run por defecto sin mutaciones,
  `--stage`, `--activate` y `--rollback`. Llama escucha en `127.0.0.1:8081` y
  el supervisor usa socket Unix, con timeout de 420 s en relay/supervisor y
  presupuestos de 90/260/25 s para carga, inferencia y limpieza, y prompt
  explícito con las claves `evidence_ids`, `hypothesis`, `pack` y `draft`.
- Pruebas locales: 55 tests dirigidos en total, incluidos transporte,
  despliegue, cola, perfiles y fixtures, y `git diff --check`. La aplicación
  mock permanece explícita; ningún fallo real se sustituye por simulación.
- Verificación en vivo: ejecución n8n **21** terminó `success`. Se crearon
  tres evidencias con `model=gemma-4-e4b`, `verification_status=HYPOTHESIS`,
  `provider=QA_PLACES_MOCK`, `execution_id=21` y lotes en CRM QA. La
  verificación visual Chromium abrió GUARDIAN, MOTOR y FORTALEZA y confirmó
  los tres estados. Open WebUI en CT631 también respondió con Gemma real.
- Estado final seguro: llama en `127.0.0.1:8081`, ingreso compartido en
  `192.168.1.67:8080`, broker mTLS activo, `on-demand-enabled` presente,
  `request.json=null`, `consumer.json=null`, reserva liberada y workflow
  inactivo. La segunda aplicación devolvió `UNCHANGED`.
- Paridad: n8n comparte digest `53004142…` en ambos entornos, pero CRM API es
  `6328807f…` en PROD frente a `c22d2427…` en QA, CRM UI `db0bf8a6…` frente a
  `fb17d432…` y Signals Worker `0b23cfb7…` frente a `e03d8ee8…`. El esquema
  productivo no contiene `linkedin_import_batches` ni
  `linkedin_research_evidence`. Documentar esas diferencias no las resuelve;
  la promoción QA → PROD exige autorización y aceptación separadas.
- Pendiente: revisión independiente Codex, prueba manual del PO y decisión de
  promoción. No se activaron contactos comerciales ni acciones externas.

### 14/12/2026 · Fase 7 · #416 · Réplica histórica · IN PROGRESS

Codex, ronda implementation, rama exclusiva `ops/lss-416-replica`, worktree
`/tmp/lss416-replica`, base `47cb5495b5c81bcca1d257790f10ce23aeb3d583`.
Alcance exclusivo en `services/infra-sistenovo-qa/lss/workflows/replica*`
y coordinación en este plan, ROADMAP y CURRENT-STATUS. Recuperar el canvas
del export edf29517 sin alterar Research ni producción. El PO solicita la
réplica en CT637. Mantener el contacto manual y separar importación de UAT.

[JSON importable](../../../services/infra-sistenovo-qa/lss/workflows/replica-3packs.json)
y [verificador](../../../services/infra-sistenovo-qa/lss/workflows/replica_3packs.py).
En el directorio de ambos, ejecutar `python3 replica_3packs.py /ruta/export.json`
para comparar o añadir `--write` para regenerar desde el export original revisado.
Se comprobaron localmente 42 nodos, 14 notas completas, 29 conexiones y sintaxis JS.
Sin credenciales. Seis peticiones apuntan al CRM QA. Búsqueda e invitación
y las tres escrituras posteriores quedan desactivadas sin URL para evitar
contactos y actividad ficticia. Las notas históricas y la referencia a
Current Query siguen intactas. Los contratos antiguos no están validados.

CT637 BLOCKED por acceso. Verificar backup y ausencia de duplicados antes de
importar como flujo nuevo inactivo en el proyecto QA de Research. Comprobar
por reexportación nombre, nodos, notas, posiciones, conexiones y aislamiento
antes de enlazar credenciales QA. Ante fallo archivar solo la copia nueva.
Sin ejecución, aceptación ni modificación de Research o producción.

#### Acceso resuelto y réplica desplegada · 14/12/2026

El PO autorizó el acceso privilegiado de QA. [PR #428](https://github.com/eduardo152030/mailerblend-platform-infra/pull/428).
[Importador](../../../services/infra-sistenovo-qa/lss/workflows/replica_apply.py)
en CT637 con el módulo apply_research_workflow de #419 en PYTHONPATH y el JSON
por stdin. Simulación por defecto, aplicación con `--apply`. Snapshot privado de
cuatro grafos verificado antes del alta. [Réplica QA](https://qa-n8n.mailerblend.com/n8n/workflow/Lss3Packs416v1)
en el proyecto de Research, inactiva. CREATE_INACTIVE, CREATED_INACTIVE y
UNCHANGED. Export CLI de n8n idéntico a la lectura de los cinco campos
gestionados. Seis enlaces a la credencial CRM QA de Research. Rutas presentes
en OpenAPI y editor HTTP 200. Sin alteración de los cuatro grafos anteriores.
Rollback mediante archivo exclusivo de la nueva réplica tras verificar ID.
No se ejecutó el circuito comercial. La credencial de importación de servicio
no acredita permisos de editor en las rutas históricas. Quedan pendientes
la revisión visual, los contratos y la aceptación del PO. Sin cambios en PROD.

### 14/12/2026 · Fase 7 · #416 · Circuito comercial IN PROGRESS

PO acepta el canvas #428 y solicita E2E QA, Outline y cierre EVA. Codex
`ops/lss-416-commercial`, worktree `/tmp/lss416-commercial`, base
`f46367876f4e477d00e279320fd0b5444a86fba5`, ronda implementation.
Alcance exclusivo LSS QA, contratos CRM y workflow existente, coordinación
en roadmap. Producción solo lectura. Sin contactos ni actividad simulada.

Incluye el control humano de cualificación en CRM UI (api.ts y detalle
LinkedIn), sin cambiar las transiciones ni permisos. El PO autoriza detener
únicamente Open WebUI CT631 hasta indicación del PO o fin de su validación.

Extensión PO · Barcelona. Hasta tres Text Search reales con la cuenta de
CT620, una por pack sobre términos Maps de la KB, sin Details, PageSpeed,
reintentos ni contacto. No copiar datos personales. Registrar consumo
antes de cada solicitud y separar empresas de identidades LinkedIn.

### Reanudación Google Cloud · 14/12/2026 · #416

Base b569d05ed2e086c34c249e3302bd3d28457b736e. El PO autoriza validar
GUARDIAN, FORTALEZA y MOTOR con las nuevas credenciales QA y preparar la
compatibilidad de CT620 sin despliegue. Una consulta Places New y una
medición PageSpeed como máximo por pack. Sin reintentos, contacto, cambios
de producción ni arranque de CT631. Kimi coordina MCA para IaC de permisos.

### Corrección del orden comercial · #416

Confirmado el diseño persona → empresa. Recuperar primero la identidad
del profesional de QA por consulta del pack, validar importación y solo
entonces enriquecer. Límite de una persona por pack. Las pruebas aisladas
no autorizan recolectar perfiles ni enviar invitaciones (ADR-003).

Corrección de coste solicitada por PO. Outline §5 sitúa investigación
después de aceptar la conexión. Consulta CT619 de solo lectura al flujo
archivado 4C4d7KFmUd5md3J5 encontró status=NEW, places_place_id=null,
limit=10. En QA distinguir aprobación, envío declarado y aceptación real.

[Operación y reversión QA](../../../services/infra-sistenovo-qa/lss/commercial/README.md).
Ejecución 25 dio 401 por mezclar el token de servicio con la API de usuario.
Se usan rutas QA acotadas. El editor consultaba /healthz fuera de /n8n/,
corregido en el proxy. Tras el rechazo de capacidad en 26, el PO autorizó
parar Open WebUI CT631. Sigue parado. Ejecución 27 simulada, 28–30 con
Gemma real sobre entradas sintéticas. La 30 verificó importación previa.
La 31 probó el filtro definitivo en el editor para tres relaciones NONE.
No se ejecutaron Places ni Gemma. CRM QA conserva una propuesta pendiente
por pack. Chromium verificó las tres fichas. Ninguna invitación enviada.
El flujo sigue inactivo. UAT y E2E comercial BLOCKED.

Piloto separado de Google en CT637 con nuevas claves. Tres búsquedas
correctas y tres mediciones móviles, GUARDIAN 90, MOTOR 59 y FORTALEZA
HTTP 400 sin reintento. Sin costes verificados. No se asignaron negocios a
perfiles ni se importó contenido de Google Maps. Retirado el temporal de
WSL tras verificar archivos privados. La configuración de restricciones
de Google Cloud y las credenciales de producción no se han probado.
Próximo paso, habilitar una fuente de personas aprobada y validar la rama
posterior a una aceptación real sin simular hechos ni consumir cuota nueva.

### #416 · PR #429 · revisión 01
Inicio c00f08d95dae05bfff83f6c90ca56cba2b2c299a, ops/lss-416-commercial, /tmp/lss416-commercial. Piloto manual limitado a un perfil por pack en CT637, sin automatización personal ni enriquecimiento previo a aceptación.

[PR #429](https://github.com/eduardo152030/mailerblend-platform-infra/pull/429) · [CRM QA](https://qa-lss.mailerblend.com/linkedin-sourcing). Interfaz f598ccc2 comprobada en Chromium con sesión CRM y tres plazas libres. En Profesionales confirmar la cuenta personal en LinkedIn y registrar un perfil real por pack. Aprobar el borrador en Approvals, copiarlo, abrir el perfil, enviar personalmente y registrar la acción. En Overview confirmar solo aceptaciones observadas. USER_REPORTED/UNVERIFIED indica envío declarado y HUMAN indica aceptación humana. Ninguno acredita verificación de LinkedIn.

Contrato de alta y borrador compartido con n8n. Prueba transaccional en CT637 con tres packs, reintentos, conflictos, bloqueo sin envío y rollback. ADR-003 y #238 siguen vigentes. El worker de CT620 sigue en ejecución con Chromium y montaje de sesiones. No se consultaron sesiones ni se confirmó su validez. Cero envíos y cero consultas externas de enriquecimiento en esta ronda. El flujo n8n y el relay de Gemma siguen limitados a datos sintéticos. Pendientes la primera aceptación real, el contrato de investigación real y la validación de la propuesta. FORTALEZA solo conserva HTTP 400 sin causa verificable. Sin cambios en producción ni CT631.

### #416 · PR #429 · revisión 02 · fases comerciales 1 y 2
Inicio 511c72115a89f7cfc4bca566188eb8698618df2a en /tmp/lss416-commercial, ops/lss-416-commercial. Alinear KB y conectar búsqueda humana y borradores B/C al circuito canónico en QA. Sin envíos ni consumo externo.

## Fase 7 · #416 · 14/12/2026 · Fases comerciales 1 y 2 · IN PROGRESS

[PR #429](https://github.com/eduardo152030/mailerblend-platform-infra/pull/429) · [Estrategia aprobada](https://infra-doc.mailerblend.com/doc/sistenovo-estrategia-comercial-y-mensajes-aprobados-para-linkedin-wvwJrTvFNN). CT637 b145d702. En [CRM QA](https://qa-lss.mailerblend.com/linkedin-sourcing) → Profesionales, seleccionar pack, abrir la búsqueda en LinkedIn y comprobar manualmente cargo, empresa y encaje. B predeterminada. C exige confirmar que es empresario/a de Barcelona. Un perfil por pack. El CRM crea el borrador al guardar. No registrar actividad ficticia.

Fase 1 desplegada en CRM QA. Nueve entradas activas de estrategia, tres consultas y seis plantillas B/C. Reaplicación sin cambios persistentes. Chromium verificó servicios, consultas, selector y tres borradores sintéticos B pendientes. Prueba transaccional B/C, conflicto, control previo a aceptación y reintentos con rollback. Cinco pruebas locales del grafo. Las instrucciones posteriores a aceptación están en KB. Conectar Gemma a evidencia real queda para fases 3 y 4.

Fase 2 parcial. Workflow Lss3Packs416v1 actualizado, inactivo y verificado por lectura. Cuando hay altas del piloto consulta estado por pack sin datos identificativos. Sin altas mantiene la ruta sintética. Revisión automática bloqueó aplicar y ejecutar conjuntamente por posible inferencia real. Sin ejecución n8n en esta ronda, sin llamadas de investigación, sin envíos ni cambios productivos. Faltan prueba con profesionales reales, fuente automática autorizada y verificación del recorrido n8n con el piloto. Sin cambios en CT631.

### #416 · PR #429 · revisión 03
Inicio c36dd756b3f256341ae038661209b8f5b11453b5 en /tmp/lss416-commercial, ops/lss-416-commercial. Descubrimiento automático por pack desde referencias autorizadas, piloto limitado a un perfil por pack y fixtures QA aisladas. Sin automatización web de LinkedIn.

#### #416 · PR #429 · revisión 04 · continuidad Kimi · 14/12/2026

Inicio `e618821bb4612f328d00ee4beabf9d91b9791c44` en `/tmp/lss416-commercial`,
rama `ops/lss-416-commercial`. Codex agotó su crédito durante la revisión 03;
KIMI_MOONSHOT_AI retoma la supervisión y ejecución directa.

- Recuperados los cambios locales sin commit de Codex: `exclusions()` con
  URL canónica en `commercial.py` y prueba transaccional con tabla temporal
  en `check-discovery.sh`.
- Decisión PO aplicada: Wikidata queda **desactivado por defecto**
  (`discovery.py --status` solo informa de política sin llamadas externas;
  `--allow-wikidata` / `deploy.sh --discover-wikidata` quedan como opt-in
  secundario). Descubrimiento automático primario: `CRM_CONSENTED` con
  consentimiento GDPR+marketing y `MANUAL_IMPORT`.
- Validación local: 6/6 tests `test_workflow` OK; `py_compile` OK.
- Despliegue solo QA CT637 con backup `commercial-Qi1BFZ` y copia de archivos
  `commercial-pre-kimi-20261214T190416`. `deploy.sh --discover` informó
  `WIKIDATA DISABLED_BY_DEFAULT` y `enrichment_before_acceptance BLOCKED`.
  `check-discovery.sh` PASS (exclusiones por alias de URL, deduplicación,
  borrador C, stale query, replay y rollback sin ocupar GUARDIAN).
- Chromium/Playwright (WSL) verificó CRM QA: login, Configuración con los 3
  packs KB, Profesionales 2/3 ocupadas (`MOTOR` y `FORTALEZA` en
  `PENDING_REVIEW` bajo control humano), GUARDIAN libre y borrador B editable
  con `Aprobar contenido exacto`. En n8n QA (`Lss3Packs416v1`, inactivo)
  verificó los nodos `CRM pilot status`, `Synthetic QA?`,
  `Connection accepted?`, `Enrich with Places` y `Analyze Evidence with CT630`.
  No se pulsó Execute workflow ni se consumió Gemma/Google.
- CT620 auditado en solo lectura: `linkedin-worker` healthy con imagen
  Playwright `v1.41.0-jammy`, sesión `/app/sessions/acc1/Default` presente
  (feb 2026; última búsqueda mar 2026), `has_credentials: true`. No se
  extrajeron cookies ni se probaron `/login` o `/search/people` (usa flag
  anti-detección prohibido por ADR-003 y escribe capturas en producción).
- Pendientes: revisión independiente del nuevo SHA, fuente de profesionales
  reales autorizada compatible con ADR-003, UAT y aceptación real.

#### #416 · PR #429 · revisión 05 · vigencia de sesión, bloqueo de fuente y ejecución n8n · 14/12/2026

Inicio `4863141f70ba1a7e948fad8d9fc9a92b78ec2926` en `/tmp/lss416-commercial`.

- **Vigencia de sesión CT620 (operación permitida, solo lectura):** inspección
  de metadatos de caducidad en SQLite (`mode=ro&immutable=1`, sin leer valores
  ni `encrypted_value`). `li_at` expira `2027-02-18T22:32:42Z`; `JSESSIONID` y
  `liap` expiraron `2026-05-19`. La última búsqueda real fue el 03/03/2026.
  No se ejecutó Chromium en producción ni se exportaron cookies.
- **Bloqueo explícito de captación automática real:** LinkedIn no ofrece en su
  API pública búsqueda general de personas ni envío de solicitudes de conexión.
  El único worker automatizado existente (CT620 `/search/people`) usa
  `--disable-blink-features=AutomationControlled` y scraping de navegador,
  prohibidos por ADR-003. No hay credenciales de Google PSE/Brave/Bing/SerpAPI
  en LSS QA. Por tanto, la captación automática de nuevos profesionales reales
  queda **BLOCKED** (no se declara PASS).
- **Workflow canónico n8n QA:** actualizada la nota del lienzo (Wikidata
  desactivado por defecto) mediante `workflow.py --apply` con backup
  `Lss3Packs416v1-xts_5m7d.json`, manteniendo el flujo inactivo. Ejecutado en
  Chromium/Playwright sin fixture activa: ejecución `#35` (`Succeeded`, 338 ms),
  `Synthetic QA?` → `CRM pilot status` para los 3 packs. `MOTOR` y `FORTALEZA`
  rejugaron idempotentemente `PENDING_REVIEW`; `GUARDIAN` quedó en
  `WAITING_FOR_PROFILE`. Cero llamadas a Places, PageSpeed, Gemma o LinkedIn.
- **Pendiente para E2E con 3 invitaciones reales:** fuente autorizada de
  nuevos profesionales (p. ej. LinkedIn Talent/Sales Navigator partner API,
  búsqueda pública indexada con verificación humana, o selección manual asistida)
  y registro manual de las 3 solicitudes por parte del PO.

#### #416 · PR #429 · revisión 06 · política comercial ADR-003 (10/día y envío asistido) · 14/12/2026

Inicio `eb2122723e3c0461ef37f67c7b77210fb0164f99` en `/tmp/lss416-commercial`,
rama `ops/lss-416-commercial`. Sin cambios en producción (CT618/619/620).

- **Decisión PO (2026-12-14):** respeto y adhesión a las políticas de LinkedIn
  (anti-detección, scraping no autorizado y envío desatendido siguen prohibidos).
  Máximo interno de **10 solicitudes de conexión al día en total**, compartido
  entre GUARDIAN, MOTOR y FORTALEZA (`DAILY_INVITES_GLOBAL=10`); es una decisión
  comercial interna, no un límite oficial de LinkedIn ni autorización para
  automatizar su plataforma. El workflow automatiza descubrimiento con fuentes
  autorizadas, selección/deduplicación y preparación de invitaciones. La acción
  de contacto usa la integración asistida de navegador Chromium/Playwright desde
  la ficha CRM: **Abrir perfil → Copiar → Conectar → Añadir nota → Enviar**.
  Mensajes posteriores e investigación comercial completa solo tras aceptación válida.
- **Artefactos actualizados:** `LSS-ADR-003-HUMAN-OUTREACH.md`,
  `PRODUCT-REQUIREMENTS.md`, `ARCHITECTURE.md`, `EXECUTIVE-STATUS.md`, `README.md`,
  `AGENT-HANDOFF.md`, `PRODUCTION-ACCEPTANCE-MATRIX.md`, `SECURITY-AND-RISKS.md`,
  `linkedin_rate_limits.py` (fallback 20→10), esquema 10 y `seed.sql` de QA
  (idempotente), `workflow.py` (valida `cap===10` y notas del lienzo),
  `ManualPilot.tsx` y `LeadDetailApprovals.tsx` (enlace `Abrir perfil` y guía
  asistida), `check-lss-manual-only.py` y `infra-excraper/SECURITY.md`.
- **Validación local:** `test_workflow.py` 7/7 OK (incluye `test_shared_daily_invite_cap`);
  Vitest `LeadDetailApprovals.test.tsx` 5/5 OK; `py_compile` OK.
  `test_lss_worker_security.py` no se ejecutó en WSL por falta de `flask` en el
  Python del host (sin cambios en `signals_worker.py`).
- **Pendiente:** despliegue QA CT637 autorizado, UAT, revisión independiente y
  fuente de profesionales reales autorizada. Producción intacta.

##### Revisión 06 · despliegue QA CT637 y verificación funcional · 14/12/2026

- **Despliegue QA autorizado por el PO:** `deploy.sh` aplicó `seed.sql` con respaldo
  `/opt/lss-qa/backups/commercial-sshqyz` y copia previa
  `/opt/lss-qa/commercial-pre-adr003-20261214T193846`. Contenedores `crm-api` y
  `crm-ui` recreados y `healthy`. Workflow `Lss3Packs416v1` actualizado y
  **inactivo** (`UPDATED_INACTIVE`, respaldo `Lss3Packs416v1-8de2ej4o.json`),
  listo para las pruebas manuales del propietario. Réplica histórica intacta.
- **Límite global compartido y zona horaria:** `DAILY_INVITES_GLOBAL=10` en
  `lss_crm_qa`. Se detectó que PostgreSQL usa `UTC` (`CURRENT_DATE`), por lo que
  se corrigió `linkedin_rate_limits.py` con `madrid_day_bounds_utc()` para que el
  conteo diario siga el día civil de `Europe/Madrid` (incluye CET/CEST).
- **Pruebas en CT637 (todas con rollback, sin residuos):**
  `check-discovery.sh` PASS; 3/3 tests unitarios `test_linkedin_rate_limits.py` OK;
  límite global compartido GUARDIAN+MOTOR+FORTALEZA (7 enviadas → 3 restantes;
  10 enviadas → 0 restantes y `can_send=false`; actividad de ayer excluida);
  circuito sintético `PENDING_REVIEW → approve → AWAITING_MANUAL_ACTION →
  USER_REPORTED_SENT/UNVERIFIED (investigación bloqueada) → ACCEPTED →
  research_allowed=true → borrador MESSAGE OK`. Plazas reales MOTOR/FORTALEZA
  (`AWAITING_MANUAL_ACTION`) y GUARDIAN (`WAITING_FOR_PROFILE`) conservadas.
- **Producción:** CT618/619/620 sin cambios.

###### Revisión 06 · remediación de revisión independiente Codex · 14/12/2026

Codex CLI 0.177.4 (`gpt-6.3-astra`, mecanismo B) revisó `c38aab8f` y solicitó
cambios (2 HIGH, 1 MEDIUM, 1 LOW). Remediados sin ampliar alcance:
- **HIGH (contador):** `get_current_status` ahora suma `linkedin_activity_log` y
  los eventos `USER_REPORTED_SENT` vigentes de `linkedin_action_events` (por
  `action_type='INVITE'`), en el intervalo UTC del día civil `Europe/Madrid`.
  Verificado en CT637 con rollback: 10 envíos declarados entre los 3 packs →
  `sent_today=10, remaining=0, can_send=false`.
- **HIGH (tope API):** `PATCH /rate-limits/DAILY_INVITES_GLOBAL` rechaza valores
  >10 con HTTP 422 y negativos con 400.
- **MEDIUM/LOW (tests):** fechas naive tratadas explícitamente como UTC; añadidos
  casos de transición CET/CEST (23 h y 25 h). 4/4 tests OK en CT637.

### #416 · Piloto asistido tras #429
Inicio a1bebf80092bb1f7b7296e676b7947594f940dec en /tmp/lss416-assisted, ops/lss-416-assisted. Cupo común de 10 diarias y 50 semanales, lunes a viernes de Madrid. Operación humana con propuestas aprobadas.

## Fase 7 · #416 · 14/12/2026 · Piloto asistido · IN PROGRESS

Tras [#429](https://github.com/eduardo152030/mailerblend-platform-infra/pull/429), CT637 QA e810ee23. [CRM QA](https://qa-lss.mailerblend.com/linkedin-sourcing) → Profesionales → MOTOR y FORTALEZA → Revisar ficha → Approvals. Dos textos B aprobados. Copiar texto aprobado, abrir el perfil, comprobar cuenta, identidad y ausencia de invitación previa. Enviar personalmente desde LinkedIn y pulsar «Ya envié la invitación» solo después del envío. Confirmar aceptación únicamente cuando se observe en la red.

Cupo global según registros CRM de los tres packs en Europe/Madrid. Hoy 0/10 y semana 0/50. Prueba de calendario en CT637 con fines de semana, límites y CET/CEST. Chromium aislado verificó ambos enlaces y copia exacta sin abrir LinkedIn. Presupuesto y controles habilitados en ambas fichas al verificar. No hay envío ni aceptación registrados. La compuerta de investigación devuelve false para ambas. El piloto publica la elegibilidad tras envío y aceptación vigentes, sigue pendiente la ejecución de investigación real.

CT620 expone salud y configuración. No certifica una sesión personal activa. Sin automatizar LinkedIn, acceder a cookies, modificar CT620 o CT631 ni consumir APIs de enriquecimiento. El presupuesto de CRM no observa acciones externas hasta que se registran.

#### #416 · PR #430 · continuación · corrección de reportes falsos y piloto real · 14/12/2026

Continuación desde `32e8619285aa8df76ddce579fa9c4e3b899af852` (PR #430,
`ops/lss-416-assisted`, worktree `/tmp/lss416-assisted`). Sin cambios en producción.

- **Evaluación del worker histórico CT620:** `/job/invite` usa
  `--disable-blink-features=AutomationControlled`, ejecución headless en segundo
  plano, delays/tecledo simulado y capturas de perfiles, y devuelve éxito incluso
  sin verificar el estado Pendiente. Esas prácticas se mantienen prohibidas por
  ADR-003 y las políticas de LinkedIn. Solo se reutilizan los selectores DOM de
  Conectar/Añadir nota/Enviar en `attended_send.py` (navegador visible supervisado,
  sin flags anti-detección ni capturas).
- **Prueba de sesión `acc1` en CT620 (solo lectura, sin evasión):** al abrir los
  tres perfiles sin flags anti-detección, LinkedIn redirige a `/authwall`.
  No se intentó eludir el muro ni modificar CT620; el envío automático desatendido
  queda descartado y el envío real se realiza desde la sesión asistida del PO.
- **Corrección de Marisa Almazor (GUARDIAN):** tenía un `USER_REPORTED_SENT`
  registrado 6 s tras aprobar sin envío real. Se añadió corrección transaccional
  (`correct_event` revierte `manual_action_status` a `AWAITING_MANUAL_ACTION` si
  no hay aceptación posterior), migración `32_linkedin_report_correction.sql`
  (unicidad solo de reportes vigentes) y filtrado de eventos corregidos en
  `assisted_status`. Estado corregido en QA: `reported=false`, `eligible=true`.
- **Piloto real preparado (3 profesionales):** Carlos Gallardo Piqué (FORTALEZA,
  B), Marisa Almazor (GUARDIAN, C) y Yago de la Sotilla (MOTOR, B) están en
  `AWAITING_MANUAL_ACTION` con `eligible=true`, cupo 0/10 diario y 0/50 semanal.
  Ninguno se registra como enviado hasta que el PO confirme el envío real.
- **Pruebas:** `test_workflow.py` + `test_attended_send.py` 9/9 OK; Vitest
  `LeadDetailApprovals` 5/5 OK. Desplegado en CT637 QA (`crm-api` healthy).

##### PR #430 · endurecimiento previo al piloto real · 14/12/2026

- Clave de idempotencia por intento de envío en `LeadDetailApprovals.tsx` para
  permitir reenviar desde la UI tras corregir un reporte falso.
- `report_manual_action` y `correct_event` ignoran/bloquean eventos ya corregidos;
  `correct_event` bloquea doble corrección y serializa con otros envíos vigentes.
- `attended_send.py`: dominio estricto `linkedin.com`/`*.linkedin.com` sin
  credenciales embebidas, verificación de digest SHA-256 del texto aprobado,
  nota obligatoria y coincidente, confirmación humana en sesión visible y
  comprobación de `Pendiente` restringida a `.pvs-profile-actions` en el perfil exacto.
- Pruebas: 9/9 unittest y 5/5 Vitest OK. UI y API actualizadas en CT637 QA (`healthy`).

##### PR #430 · sesión CT620 expirada y ciclo de corrección validado · 14/12/2026

- Comprobado `/feed/` con la configuración actual del worker en CT620: redirige a
  `https://www.linkedin.com/login/?session_redirect=...`. La sesión `acc1` está
  expirada; el envío automático queda detenido hasta que el PO vuelva a iniciar
  sesión. No se intentó eludir el login ni modificar CT620.
- Ciclo real en PostgreSQL de CT637 QA (con migración 32 y rollback):
  reporte (1/10) → corrección (`AWAITING_MANUAL_ACTION`, 0/10) → reenvío con
  nuevo ID (1/10). UI desplegada en QA con clave por intento.

##### PR #430 · preaprobación A/B y runner automático Playwright · 14/12/2026

- **Decisión PO:** las plantillas A/B/C de la primera invitación quedan
  **preaprobadas automáticamente** (`approved_by='PO_POLICY_AB'`), sin revisión
  manual por lead; los mensajes posteriores a aceptación siguen requiriendo revisión.
- **Causa de la discrepancia de sesión con Codex:** Codex comprobó `acc1` a las
  ~20:11 UTC con `li_at` vigente; a las 20:45 UTC LinkedIn eliminó/invalidó `li_at`
  (verificado en metadata SQLite sin leer valores), por lo que las comprobaciones
  posteriores (tanto headless como headed Xvfb) redirigen a `/login`.
- **Runner integrado (`attended_send.py --queue --watch --confirm-send`):** lee la
  cola aprobada del CRM QA, abre un único navegador visible (login personal con
  `--login-first`), ejecuta `Abrir perfil → More → Connect → Add a note → Send`,
  verifica `Pendiente` en el perfil exacto y registra el resultado en el CRM.
  Workflow `Lss3Packs416v1` actualizado (`queued_for_playwright=true`), inactivo.

##### PR #430 · cola de servicio para CT620/n8n sin JWT manual · 14/12/2026

- Nuevos endpoints `GET /service/attended-queue` y `POST /service/attended-result`
  protegidos por `X-LinkedIn-Import-Token` (misma credencial de servicio de n8n),
  eliminando la dependencia de PC personal, WSLg y JWT manuales.
- Verificado en CT637 QA con rollback: cola devuelve los 3 profesionales reales
  (0/10 diario, 0/50 semanal); `attended-result` rechaza envíos sin verificación
  `Pendiente` (409) y registra de forma idempotente los verificados.
- Sesión `acc1` en CT620: reautenticada con las credenciales aportadas por el PO
  (nuevo selector React `input[type=email]`/`button:has-text("Iniciar sesión")`).
  `/feed/` carga autenticado; los enlaces directos `/in/` reciben `authwall` de
  LinkedIn desde la IP de CT620. No se evade el muro ni se registran envíos ficticios.

###### PR #430 · remediación P0/P1 de revisión independiente · 14/12/2026

- `app.include_router(router)` movido al final de `commercial.py` (FastAPI no
  registraba `/attended-queue` ni `/attended-result` por HTTP).
- La cola incluye `eligible=true` y `attended-result` exige `digest` coincidente,
  revalida elegibilidad dentro de la transacción con `FOR UPDATE` y gestiona `23505`.
- Mensajes posteriores (`MESSAGE`) vuelven a insertarse con `approved=NULL` para
  revisión humana; preflight `/manual-pilot/ready/{id}` recupera `require_linkedin_editor`.
- Verificado por HTTP real en `crm-api:8080`: rutas en OpenAPI, 3 elementos válidos
  para `validate_preflight` y rechazo 409 sin `pending_verified`.
