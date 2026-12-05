# Piloto de inferencia bajo demanda de CT630

Fase 7 · [#173](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173).
Preparación y pruebas aisladas aprobadas el 5 de diciembre de 2026
(Europe/Madrid). Rama `feat/lss-ct630-on-demand-173`, worktree
`/tmp/lss-ct630-on-demand-173`, base
`7398db986d70b8d5f8750621afcdb02f1fa610c2`.
La activación requiere revisión independiente y autorización del SHA exacto.

## Contrato de ejecución

n8n conserva el mismo endpoint, token QA y transporte cifrado de
[CT637 a CT630](../README.md). El comando forzado valida la solicitud y
envía la fixture al socket Unix de CT630, modo 0600 y UID de relay
comprobado. El supervisor llama a llama.cpp en loopback con el mismo
modelo, prompt, esquema y `autoload=false`. El broker fijo de PVE escucha
en TCP 8446 y acepta TLS 1.3 mutuo, CA dedicada, certificado de cliente
fijado por SHA-256 y origen de CT630. Solo acepta POST
`/v1/reservations/acquire` y `/v1/reservations/release` para
`ct630/lss-qa/gemma-4-26b`. La solicitud contiene perfil e ID UUID.
Las credenciales de administración de PVE quedan fuera del diseño.

El broker concede una reserva de 420 s si puede obtener el lock común,
alcanza 22.020.096 KiB de MemAvailable en PVE y la admisión está
verificada. Solo existe una reserva persistente. Expirar la reserva
bloquea nuevas admisiones hasta reconciliar el ID. El supervisor limita
carga y readiness a 90 s, inferencia a 260 s y limpieza a 25 s.
Cada petición al broker dispone de 6 s. El socket y el relay conservan
los límites existentes. Se permite una petición y no hay reintento
automático. Un Gemma preexistente puede estar cargado o dormido. Con
reserva vigente, la propia inferencia acotada puede despertarlo con
`autoload=false`. El supervisor no reclama esa carga ni la descarga.
El relay manual sigue exigiendo loaded. Otros estados ambiguos o un
modelo competidor cargado o en transición detienen la operación.

La señal auditada es ID de solicitud y fase. Los registros persistentes
se escriben antes de mutar y conservan la propiedad de carga. El
supervisor sobrevive a una desconexión de n8n. Al reiniciar intenta
reconciliar fases seguras. Si una petición encuentra trabajo pendiente
y logra reconciliarlo, devuelve 503 para que el usuario repita manualmente. Ante carga, inferencia o descarga de resultado incierto
bloquea nuevas peticiones y conserva la reserva. El rollback conserva los
registros y nunca borra un lock para desbloquear admisión.

## Verificación previa a una activación autorizada

1. Verificar identidad y versiones de PVE, CT630 y CT637, que TCP 8446
   está libre y que la versión de llama.cpp presenta los estados y rutas
   comprobados en el candidato. Comprobar reloj sincronizado, presupuesto
   de cgroup para CT630 y reserva real con el perfil fijado.
2. Inventariar todos los accesos que podrían cargar o usar los modelos
   compartidos durante el piloto, incluidos autoload, tareas programadas y
   operaciones manuales. Demostrar exclusión de esos caminos durante la
   reserva. Los trabajos locales cooperantes mantienen el lock mediante
   `capacity_broker.py --compete COMANDO ARGUMENTOS` durante todo su
   procesamiento en foreground y dentro de un cgroup controlado. La prueba
   de este adaptador no acredita cobertura de consumidores existentes. Si
   queda cualquier camino ajeno al gate o sin exclusión demostrable,
   mantener ausente `/etc/lss-capacity/admission-verified` y no activar.
   El broker aplica admisión cooperativa y no impone un límite de memoria
   al resto de PVE.
3. Guardar configuración, unidad, relay y prompt actuales con sus SHA y
   modos. Instalar los archivos exactos de [la declaración de instalación](install-map.json),
   como root y sin escritura de los usuarios de servicio. Mantener el
   directorio original del relay 0700. Las copias del supervisor se leen
   desde su árbol separado, sin acceso al token QA del relay. Asegurar que
   ambas copias del relay y prompt coinciden con la revisión aprobada.
4. Crear las cuentas de los sysusers declarados. Provisionar certificación
   TLS con CA y client key dedicadas, SAN IP del broker, huella DER exacta
   de CT630 y las rutas `LoadCredential` de las unidades. Instalar los
   ficheros privados con modo 0600. Verificar TLS estricto,
   `IPAddressAllow` efectivo y filtrado de TCP 8446 en el host desde
   otros orígenes. Mantener el socket de supervisor accesible solo al relay
   forzado. El broker sirve como su usuario dedicado sin capacidades de
   administración de PVE.
5. Con el broker apagado, crear `/var/lib/lss-capacity` con modo 0700 y
   propietario `lss-capacity`. Inicializar una única vez como ese usuario:
   `python3 /opt/lss-capacity/capacity_broker.py --initialize`. Si ya
   existe estado, conservarlo y reconciliarlo antes de seguir. Arrancar
   la unidad de broker y el socket del supervisor únicamente durante la
   ventana autorizada. Mantener aún ausente `on-demand-enabled`.
6. Con el lock CT637 y bajo el [runbook de QA](../../../../../../docs/runbooks/CT637-SHARED-QA.md),
   confirmar que no hay reservas ni inferencias previas. Comprobar mTLS
   negativo y registrar la cobertura observada del gate. Con esa cobertura
   verificada, habilitar la atestación protegida y verificar una reserva
   aislada con el cliente mTLS de CT630, el rechazo a un competidor en ambas
   direcciones y la negativa bajo el umbral. Liberar la reserva de prueba
   antes de crear `/opt/infra-llm/lss-qa/on-demand-enabled` como root con
   modo 0600.
   Verificar desde n8n una ejecución con Gemma descargado, otra con Gemma
   previamente cargado, y las negativas de ocupación/desconexión. Acreditar
   memoria real, tiempos, reconciliación, ejecución e inferencia. Mantener
   el workflow inactivo para automatización.

## Reconciliación y rollback

Impedir nuevas peticiones y drenar primero el relay y el supervisor.
Consultar el ID y fase en el journal, la reserva de PVE y los estados de
llama.cpp. En fases inciertas, un operador debe confirmar que no quedan
solicitudes en vuelo y que cualquier modelo cargado por la reserva ya se
descargó. Con el socket detenido, ejecutar
`inference_supervisor.py --acknowledge-quiescent ID` bajo la misma
identidad de servicio, `StateDirectory`, entorno y `LoadCredential`
de la unidad mediante una ejecución local controlada. Comprueba el ID y
el modelo, libera la reserva de forma idempotente y limpia el estado
activo. Conservar evidencia antes y después. Si falta confirmación
mantener la reserva bloqueada.

Para volver al relay manual, detener el ingreso QA, drenar, reconciliar
y verificar reserva libre. Retirar `on-demand-enabled` y la atestación,
detener las dos unidades y el socket nuevos, restaurar el relay y prompt
anteriores y retirar la identidad mTLS dedicada. Conservar journal,
certificados de CA según política y backups. Reactivar el socket original
y probar la negativa con ventana cerrada y el recorrido manual aprobado.
El modelo previamente cargado permanece bajo su propietario. El
workflow CRM real, si se instaló, se revierte al export previo en n8n
bajo el mismo lock de CT637.

## Preparación de n8n → CRM

El [renderizador](../../../workflows/render_crm_import_qa.py) parte del
grafo mock versionado y genera un candidato inactivo con URL interna
`http://crm-api:8080/v1/linkedin-sourcing/leads/import/service`.
Generar el JSON con `python3 render_crm_import_qa.py` desde el directorio
de workflows. El resultado no contiene credenciales. Esperar
`READY_FOR_E2E`, preservar el export anterior y vincular en el editor
la credencial Header Auth `X-LinkedIn-Import-Token` provisionada desde
`LSS_CRM_LINKEDIN_IMPORT_SECRET`. Conservar la clave lógica del fixture
y verificar ambos IDs y el replay en CRM/Chromium. La persistencia de
evidencia y recomendaciones sigue el contrato que confirme Kimi.

## Resultado de preflight y frontera de exclusión

5 de diciembre de 2026 (Europe/Madrid). En lectura a las 05:57, PVE
tenía 23.391.416 KiB disponibles y el ancestro cgroup de CT630 limitaba
la memoria a 23.622.320.128 bytes. Dentro del CT se observaron
3.200.684.032 bytes de memoria en uso y 170.414.080 bytes de swap.
Gemma figuraba como sleeping y Qwen descargado. No apareció un timer
de modelos en systemd ni un override aplicable de autoload en el
proceso. El contrato de llama.cpp habilita autoload por defecto.
Estas lecturas son instantáneas y no reservan memoria.

CT631 Open WebUI usa la API LAN de forma directa. Cline también tiene
un cliente directo documentado, con actividad actual sin verificar.
Otros clientes con credenciales LAN y procesos locales siguen dentro
del perímetro de admisión. Los sondeos de salud son observacionales.
Con un solo slot, el tráfico directo puede cargar o despertar un modelo
o provocar competencia con una reserva QA.

El cambio mínimo para exclusión global debe conservar la URL y el
contrato de los consumidores, con un único ingreso controlado delante
del router llama.cpp y el backend limitado a loopback con acceso
restringido. Cada petición que pueda consumir memoria debe conservar
el permiso compartido durante toda la operación upstream, incluida
una respuesta en streaming. La reserva QA toma exclusión y espera o
rechaza tráfico competidor antes de tocar el modelo. Deben cubrirse
gestión de modelos, autoload, wake, tareas locales y el acceso directo
al backend. El gate cooperativo de PVE sigue cubriendo solo los trabajos
que lo usan. Una comprobación HTTP previa sin retener el permiso no
demuestra exclusión.

Ese cambio de ingreso compartido requiere autorización separada y
pruebas de Open WebUI, Cline, cargas locales, concurrencia, abortos y
bypass. Mientras tanto, mantener el piloto deshabilitado. La corrección
de wake se prueba aislada en este PR. Su reversión restaura el relay y
supervisor del SHA anterior y conserva las reservas inciertas.
La primera aceptación n8n–CRM puede usar la ventana manual aprobada
si cumple capacidad y exclusión, independientemente de este piloto.

## Contrato de proveedor y cola persistente

La preparación aislada define `lss-inference-v1` con [configuración
versionada](providers-v1.json) y selección WAIT predeterminada.
ALTERNATIVE solo consulta alternativas explícitas; esta versión excluye
adaptadores externos. REJECT conserva un fallo explícito. La disponibilidad
se comprueba antes del despacho. Un timeout de ejecución mantiene la
admisión ocupada hasta reconciliar el trabajo. El contrato conserva IDs,
prompt, esquema, límites, referencias de credencial, métricas y coste
opcional; nunca transmite credenciales a n8n.

El listener Unix usa FIFO SQLite con cuatro pendientes, vencimiento de
1800 s configurable por `LSS_QUEUE_TTL_SECONDS`, cancelación pendiente y
una reclamación activa duradera. El proceso hijo único toma la reserva
real de PVE antes de tocar el modelo. WAIT repite solo rechazos de
admisión confirmados; una ejecución incierta retiene su estado. Un reinicio
conserva pendientes y bloquea una reclamación activa hasta reconciliar.
Solo se almacenan IDs, la fixture sintética y recibos saneados. Los
recibos se conservan durante el TTL con un máximo de 64 entradas.
Un pendiente vencido o cancelado ya no aparece en status.

Con el toggle on-demand activo, el mismo POST autenticado acepta
`{operation: "submit", job_id, input}`, `{operation: "status", job_id}`
y `{operation: "cancel", job_id}`. Usar un ID estable. El renderer
`--queued` produce el candidato inactivo con sondeos cada 10 s y
presupuesto de 2300 s para el TTL inicial de 1800 s. Ajustar el
presupuesto del workflow si se cambia el TTL, considerando los
límites de la instancia n8n. Vincular la credencial tanto en submit
como en status. El renderer sin flag conserva la ejecución síncrona
para el primer E2E con ventana manual. Drenar ese camino antes de
cambiar el toggle.

El worker carga el registro de proveedores al arrancar. La instalación
solo registra el adaptador CT630. La selección de un alternativo y
la validación del recibo se prueban con un mock. Tras un crash con
reclamación activa, detener listener y worker, acreditar quiescencia,
reconciliar el modelo y la reserva, y entonces usar
`inference_supervisor.py --reconcile-queue-job ID` bajo la identidad
de servicio. Conservar SQLite y logs; no reintentar el job a ciegas.

CT631 y Cline necesitan pasar por el mismo ingreso de modelos, con el
backend protegido contra bypass; builds/backups controlables deben usar
el gate de capacidad durante su ejecución. Esto requiere medición y
autorización de alcance separadas. DNS, CRM, Postgres, autenticación y
sondeos de salud siguen fuera de la cola pesada. Mac y proveedores
externos quedan sin adaptar ni activar.

El módulo `shared_admission.py` prueba el permiso local de un futuro
ingreso común: toma el mismo lock CT630 y conserva el marcador ante
terminación ambigua. El proxy HTTP y su cierre de rutas directas aún
requieren implementación y pruebas de compatibilidad. Ningún listener
o cambio de red productivo se incluye en esta ronda.

El adaptador HTTP aislado conserva ruta y query OpenAI, autenticación de
cliente y cuerpos SSE. Si el cliente se desconecta, sigue drenando
upstream antes de consultar la prueba de terminación. Una prueba negativa
conserva el marcador; solo health y listado de modelos sin query se
clasifican como observacionales. El adaptador necesita un ingreso con
límite de espera y cuerpos, una prueba de terminación para el llama.cpp
fijado y una reserva del dominio de capacidad durante todo el trabajo.
El runner de competidores PVE ya serializa los trabajos cooperantes.
Quedan pendientes el cableado de ambos dominios, el cierre del acceso
directo, la continuidad de Open WebUI/Cline y un ensayo de rollback
sobre ese ingreso. Producción y rutas actuales permanecen en solo lectura.
