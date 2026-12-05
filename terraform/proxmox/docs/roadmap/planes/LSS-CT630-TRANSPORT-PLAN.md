# LSS · Transporte cifrado hacia CT630

4 de diciembre de 2026 (Europe/Madrid). Fase 7 · Wave 4. Base de ronda
`4ab19bfeefb89499c0e734747d6501bef64db5a8`. Rama
`feat/lss-local-ai-transport`; worktree
`/tmp/mailerblend-platform-infra-lss-local-ai`. Seguimiento #218/#219 y [PR #298](https://github.com/eduardo152030/mailerblend-platform-infra/pull/298).
El propietario seleccionó `gemma-4-26b`. Consultar [paridad y
activación](LSS-PRODUCTION-QA-PARITY-PLAN.md) para el baseline.

## Alcance

Añadir inferencia real al workflow `LssCommercialQa1`, preservando el
workflow anterior y la credencial del worker. La ruta sigue en backend
LSS aislado. Usa el router actual con un socket Unix que entrega una
conexión SSH autenticada a CT630. El destino autorizado de inferencia
es únicamente POST `/v1/chat/completions` del llama.cpp existente en
CT630. No cambia CT639 ni el aislamiento de credenciales humanas.
La respuesta solo admite referencias verificadas y una hipótesis de
vocabulario limitado. El pack y borrador quedan pendientes.

El [contrato operativo](../../../services/infra-sistenovo-qa/lss/inference/transport/README.md)
documenta las unidades, la clave restringida, el token QA, la aceptación
y la reversión. El cambio añade una entrada dedicada de clave
privilegiada con comando forzado en CT630, por lo que su activación
requiere revisión reforzada y autorización específica. El servicio
SSH existente se conserva. No se cargan modelos de forma automática
desde n8n. La guarda de PVE sigue aplicando al calentamiento coordinado.

## Baseline histórico antes de la activación

- #297 integrado en main con revisión independiente del SHA
  `97661d5d16a533c6b2be124d3a626820aa38fd9b` y los tres checks
  aprobados. Merge `b086087d1307e2e80feb99af2fcd2ec548aa94ac`.
- [n8n QA](https://qa-n8n.mailerblend.com/n8n/):
  `lss-n8n-owner@example.test`, referencia CT637
  `/opt/lss-qa/n8n-owner-identity.json`.
- [CRM LSS QA](https://qa-lss.mailerblend.com/linkedin-sourcing):
  `lss-review@example.test`, referencia CT637
  `/opt/lss-qa/lss-review-identity.json`. Ambas referencias verificadas
  root 0600. Recuperación por operador autorizado mediante transferencia
  protegida directa al gestor aprobado, sin imprimir el contenido.
- n8n HTTPS autenticado y ejecución manual 3 previa. Verificados en
  desarrollo casos negativos de ruta, token, codificación, referencia
  de evidencia, modelo frío y salida con draft indebido. Se validó en
  JavaScript local el resultado y el rechazo de procedencia incorrecta.
  El transporte y workflow extendido estaban en implementación local
  antes de la revisión y activación de QA. Systemd, Compose y Nginx
  pasaron validación de sintaxis en CT637 con archivos temporales.
- La revisión pidió cerrar la carrera de carga de modelos, fijar los
  valores y el hash de la fixture y explicitar el cierre de conexiones
  al revertir. El relay usa `autoload=false` y requiere una ventana
  root de 15 minutos tras el calentamiento con guarda. La prueba
  negativa del binario CT630 `b1b770d` devolvió HTTP 400 para Gemma
  descargado y confirmó que siguió descargado. Los valores canónicos
  de Places y el hash quedan fijados y se rechazan discrepancias.
  La fase de reversión identifica los responsables y el drenaje.
- CRM desplegado sigue en `9a803d57`, autenticación GoTrue y Leads 200,
  Dashboard y KB 500. [Dependencia comunicada a Kimi](https://github.com/eduardo152030/mailerblend-platform-infra/pull/289#issuecomment-7419380489).
  Entrada histórica SUPERSEDED: #289 y migración 30 se desplegaron después;
  execution 8 verificó persistencia, lead/batch y replay reales. El piloto
  autónomo sigue HOLD y no forma parte de esa aceptación.

La revisión, activación y ejecución siguientes se registran en el
checkpoint de runtime. La conexión del import sigue condicionada al
despliegue acreditado por Kimi.

## Resultado de activación en QA

4 de diciembre de 2026, Europe/Madrid. Ronda documental
`ops/lss-inference-acceptance`, worktree
`/tmp/mailerblend-platform-infra-lss-inference-acceptance`, base
`5cb67b6cd312d296adb565e97bb7279790dafea8`. [PR #299](https://github.com/eduardo152030/mailerblend-platform-infra/pull/299). #298 se integró con
aceptación del propietario del SHA `0b7b3aebdd9af028bbab0b2842030df6e51ce8fc`,
revisión independiente exacta y checks aprobados. [Evidencia de runtime](https://github.com/eduardo152030/mailerblend-platform-infra/pull/298#issuecomment-7420176528).

- Host CT630 fijado por ED25519. Se añadió una clave SSH dedicada de
  CT637 con comando forzado, origen `192.168.1.74` y sin forwarding.
  La clave de llama.cpp permaneció en CT630. Se conservó su archivo de
  claves anterior en
  `/opt/infra-llm/lss-qa/authorized-keys.before.ROzVKo`.
- CT637 habilitó el socket persistente
  `/opt/lss-qa/inference/socket/llama.sock`. El router LSS lo monta en
  `/etc/nginx/lss-inference/llama.sock`. TCP 8090 no está publicado.
  La credencial cifrada n8n **LSS QA CT630 Inference** usa un token QA
  dedicado con copias root 0600 fuera de Git en los dos hosts.
- Negativas reales: ruta ajena 404 y petición anónima 401 por el socket
  SSH. Desde la propia red de n8n, una petición con credencial válida
  devolvió 503 con la ventana de calentamiento cerrada. La prueba
  directa del binario fijado confirmó que `autoload=false` rechaza
  Gemma descargado y no lo carga.
- Chromium autenticado ejecutó `LssCommercialQa1`, ejecución manual
  `4`, `success`, ocho nodos y 66,747 s total. Gemma local
  `gemma-4-26b` tardó 40,641 s. Fixture `synthetic-guardian`,
  evidencia `places-001`, hash `026a080ea29b1872`,
  hipótesis `REPUTATION_REVIEW`. Pack y borrador nulos,
  calificación `PENDING`, cero incremento del contador de acciones
  externas. Se cerró la ventana después de drenar la conexión. El
  workflow se conserva inactivo para automatización.
- Se preservó el workflow anterior en
  `/opt/lss-qa/inference/workflow-before-ai.json`. La reversión usa
  el [procedimiento](../../../services/infra-sistenovo-qa/lss/inference/transport/README.md)
  y restaura la definición con la credencial de Signals Worker. La
  credencial CT630 permanece cifrada fuera del grafo restaurado.
  Para repetir una prueba real, el operador CT630 abre otra ventana
  tras calentamiento coordinado con la guarda de PVE.

## Handoff de acceso y persistencia

| Acceso | Usuario | Referencia privada en CT637 |
| --- | --- | --- |
| [n8n QA](https://qa-n8n.mailerblend.com/n8n/) | qa-user-testing-n8n@example.test | `/opt/lss-qa/n8n-owner-identity.json` |
| [CRM LSS QA](https://qa-lss.mailerblend.com/linkedin-sourcing) | qa-user-testing-crm@example.test | `/opt/lss-qa/qa-user-testing-crm.json` |

Los dos ficheros son root 0600. Para recuperar una credencial, el
operador autorizado usa el acceso administrativo estricto a CT637 y
SFTP o SCP a un destino temporal protegido con modo 0600. Importa el
JSON en el gestor aprobado y retira la copia temporal tras comprobar
la importación. Evita imprimir el contenido o introducirlo en
argumentos, tickets o chats. El navegador usa las URLs HTTPS sin túnel.

El CRM sigue pendiente del candidato revisado de Kimi. El review
[de paridad #286](https://github.com/eduardo152030/mailerblend-platform-infra/pull/286#issuecomment-7420195628)
encontró un fallo al verificar el primer apply después del COMMIT,
un guard insuficiente en la fixture destructiva y ausencia de backup
y lock previos en la compatibilidad. El review
[de importación #289](https://github.com/eduardo152030/mailerblend-platform-infra/pull/289#issuecomment-7420188736)
detectó que la credencial se comparte con intake y que el rollback
puede competir con una importación ya confirmada. Se mantiene la imagen
CRM `9a803d57`; GoTrue y Leads 200, Dashboard y KB 500. No existe
lead persistido ni replay aceptado. Continuar con el endpoint interno
y una clave idempotente estable solo tras desplegar las correcciones,
migración 30 y credencial de importación dedicada verificadas por Kimi.

### Cuentas y aceptación final de acceso

4 de diciembre de 2026 (Europe/Madrid). El propietario aprobó usar una cuenta
compartida en n8n QA. La instancia Community informa `sharing=False`.
La API nativa de n8n actualizó el nombre a QA User Testing y el email de la
cuenta propietaria existente, conservando su UUID. Un nuevo login HTTPS
verificó acceso al editor de `LssCommercialQa1` y a la ejecución manual
`4` (200, success). Se preservaron el workflow, historial y credenciales
cifradas. La cuenta CRM es personal, con rol `linkedin_sourcing:editor`
en GoTrue aislado. El acceso personal en Chromium comprobó token 200 y
Leads 200. Dashboard y Knowledge Base respondieron 500. La raíz CRM
devuelve la aplicación con HTTP 200 y no redirige. Configuración y
detalle con lead sintético quedan pendientes del candidato de Kimi.
Captura local saneada `/tmp/lss-final-qa-evidence.qocPH5/dashboard.png`.
Se entregaron las credenciales mediante `/tmp/details.txt` con modo
0600, fuera de Git.

El botón Execute solo invoca Gemma si Kimi abre una ventana protegida.
Antes de calentar el modelo, verificar al menos 22.020.096 KiB disponibles
en PVE y que CT630 esté libre para la prueba. Calentar por loopback con
la operación sintética autorizada y constatar que Gemma está cargado.
Guardar inmediatamente la época del calentamiento en
`/opt/infra-llm/lss-qa/guarded-window` en CT630, root 0600. No prolongar
la marca más allá de los 900 segundos desde el calentamiento. Al
terminar, esperar cero conexiones en `lss-qa-inference.socket` y retirar
la marca. El relay devuelve 503 con la ventana cerrada y mantiene
`autoload=false`. [Procedimiento del transporte](../../../services/infra-sistenovo-qa/lss/inference/transport/README.md)

## Candidato bajo demanda

5 de diciembre de 2026 (Europe/Madrid). Implementación y pruebas aisladas
autorizadas. El [plan del piloto](../../../services/infra-sistenovo-qa/lss/inference/transport/on-demand/README.md)
documenta broker, supervisor, verificación previa y reversión. El modo
manual actual es el camino de recuperación.
