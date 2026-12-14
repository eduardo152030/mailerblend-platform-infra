# LSS · Circuito comercial en CT637 · #416

El artefacto deriva en memoria de los JSON de #428 y #419. No se guarda
una copia con credenciales en Git. La programación queda desactivada.

1. Abrir [3 PACKS](https://qa-n8n.mailerblend.com/n8n/workflow/Lss3Packs416v1). **Execute workflow crea altas reales y borradores en QA** salvo que una fixture explícita esté activa. El nodo CRM pilot status hace POST a people por pack y aplica la consulta vigente. El GET queda reservado a fixtures. n8n prepara borradores, nunca envía ni programa invitaciones automáticas.
2. En [Profesionales](https://qa-lss.mailerblend.com/linkedin-sourcing) actualizar resultados y comprobar identidad, cargo, empresa, tamaño y fuentes. Evitar duplicados, contactos irrelevantes y comunicaciones no deseadas. Las referencias de Wikidata no prueban que el cargo siga vigente. El tamaño desconocido queda pendiente de revisión. La puntuación mide campos compatibles, no probabilidad de compra.
3. Política comercial (ADR-003, 14/12/2026): máximo interno de **10 solicitudes de conexión diarias y 50 semanales en total, lunes a viernes de Madrid**, compartido entre GUARDIAN, MOTOR y FORTALEZA (`DAILY_INVITES_GLOBAL=10`). Es una decisión comercial interna, no un límite oficial de LinkedIn ni una autorización para automatizar su plataforma. Respetamos las políticas de LinkedIn.
4. En Approvals revisar, editar y aprobar personalmente. Con la integración asistida de navegador Chromium/Playwright: pulsar **Abrir perfil** en la ficha, pulsar **Copiar** y pegar en LinkedIn → **Conectar → Añadir nota → Enviar**. Registrar únicamente envíos y aceptaciones reales (`USER_REPORTED/UNVERIFIED`). Únicamente se envían mensajes posteriores y comienza la investigación comercial completa tras una aceptación válida. Cada plaza queda reservada por pack, incluso al reejecutar. Los registros sin encaje quedan vacantes.

## Fuentes del piloto

El CRM consulta contactos activos con ambos consentimientos. Un contacto excluido veta la misma URL normalizada en cualquier fuente. Las [referencias de Wikidata](https://www.wikidata.org/wiki/Property:P6634) utilizan [datos estructurados CC0](https://www.wikidata.org/wiki/Wikidata:Licensing). El descubrimiento automático primario usa los contactos activos del CRM con consentimiento GDPR y marketing (`CRM_CONSENTED`), más la importación manual/autorizada (`MANUAL_IMPORT`). Wikidata queda **desactivado por defecto** por decisión del PO: `bash deploy.sh --discover` o `python3 discovery.py --status` solo informan de la política sin llamadas externas; `python3 discovery.py --allow-wikidata` (o `bash deploy.sh --discover-wikidata`) es un opt-in explícito y secundario. La salida de los contenedores sigue aislada. El catálogo conserva como máximo una referencia por pack y se ignoran entradas de más de siete días. La actualización del catálogo externo es operativa, sin cron. No se consultan perfiles ni sesiones de LinkedIn.

Para probar la rama sintética usar `bash fixture.sh positive` (GUARDIAN aceptado) o `bash fixture.sh negative` (ninguna aceptación), ejecutar el mismo workflow y terminar con `bash fixture.sh off`. Coordinar el uso exclusivo de QA mientras la fixture esté activa. La selección de modo es global y caduca en 15 minutos. Sin fixture vigente se vuelve al piloto real. Las fixtures no registran eventos comerciales. La positiva puede consumir Gemma bajo demanda con Places simulado. No contactar fichas sintéticas. Para comprobar exclusiones y duplicados usar `bash check-discovery.sh` antes de ocupar GUARDIAN. La prueba aísla contactos en una tabla temporal y revierte la transacción.

## Operación restringida a QA

Usar los archivos de esta carpeta en `/opt/lss-qa/commercial`. El script
`deploy.sh` verifica la imagen fijada, respalda la base, siembra los datos
de prueba y aplica el overlay solo a crm-api. `health.sh` recibe la versión
revisada de `../private-https/ct637.conf` por stdin. Valida y recarga nginx
solo ante cambio. Para `ui.sh REVISION` usar el build Vite del commit con
VITE_LSS_MANUAL_PILOT=1, VITE_CRM_UI_RUNTIME_AUTH=1 y VITE_CRM_UI_REVISION igual al SHA completo,
en ui-REVISION, con version.json y runtime-auth.js vacío para el montaje
privado. Scripts de API y UI admiten --rollback (para UI después del SHA).
Para deploy.sh incluir en commercial/ linkedin_rate_limits.py de services/infra-composable-crm/api/app/routers/v1 y el archivo linkedin_integrity.py de
services/infra-composable-crm/api/app del mismo commit. Ejecutar
bash check-pilot.sh en CT637 para validar con rollback sin envíos.
Mantener backup y fuentes previas antes de actualizar la carpeta.

Para n8n conservar la estructura de `lss/` con `apply_research_workflow.py`,
los JSON de workflows y `commercial/workflow.py`. Desde esa raíz en CT637,
`PYTHONPATH=. python3 commercial/workflow.py` calcula la huella actual.
Revisar el diff antes de usar `--apply HUELLA`. `--mock` es un perfil
explícito aislado para inferencia. Evitar edición concurrente. La
reconciliación guarda una copia privada antes de modificar el identificador
existente y comprueba la lectura posterior. Ante discrepancia detener,
identificar la copia del mismo ID y restaurar mediante el reconciliador
de #419 con el destino inactivo. No restaurar la base compartida.

## Cola de envío Playwright en CT620 / n8n (sin JWT manual)

Las plantillas A/B/C de invitación inicial se preaprueban automáticamente (`PO_POLICY_AB`).
El runner en CT620 consume `GET /v1/linkedin-sourcing/service/attended-queue` y registra
el resultado en `POST /v1/linkedin-sourcing/service/attended-result` usando únicamente
la cabecera `X-LinkedIn-Import-Token` (la misma credencial de servicio que usa n8n),
sin depender de un PC personal, WSLg ni tokens JWT introducidos a mano. El endpoint de
resultado exige `sent=true` y `pending_verified=true` (estado Pendiente comprobado en el
perfil exacto) antes de registrar el evento. Para iniciar sesión personalmente una vez en
CT620 sin instalar servicios nuevos, abrir Chromium visible bajo Xvfb y actualizar
`/app/sessions/acc1`.

## Separación de proveedores

`google_qa.py` documenta el piloto puntual cerrado en CT637, fuera del
workflow. No repetirlo. La salida directa de Docker sigue aislada.
La revisión de permisos de CT620 se prepara en
[secure-env-permissions.sh](../../../infra-excraper/scripts/secure-env-permissions.sh).
No aplicar en producción. Los archivos .env se aprovisionan fuera del
repositorio mediante `install_google.py`, sin sobreescribir archivos distintos.
La clave de producción nunca se transmite a QA. No publicar archivos .env
ni copias del editor. Usar solo identificadores de lugar para la referencia
persistente de Maps. Las métricas de rendimiento proceden de Lighthouse.
No usar contenido de Maps para redactar mensajes ni para deducir personas.

Para verificar el calendario sin actividad comercial ejecutar en CT637 desde commercial/ la orden `docker exec -i lss-integrated-qa-crm-api-1 python - <check-budget.py`. El contador se basa en los eventos declarados y en la actividad registrada. No detecta envíos ajenos al CRM. La vista de preparación comprueba el contenido aprobado y las exclusiones antes de copiar.
