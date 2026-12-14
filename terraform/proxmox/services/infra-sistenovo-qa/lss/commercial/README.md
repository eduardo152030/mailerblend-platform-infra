# LSS · Circuito comercial en CT637 · #416

El artefacto deriva en memoria de los JSON de #428 y #419. No se guarda
una copia con credenciales en Git. La programación queda desactivada.

1. Abrir [3 PACKS](https://qa-n8n.mailerblend.com/n8n/workflow/Lss3Packs416v1)
   y pulsar **Execute workflow**. Si hay altas en Profesionales, n8n consulta solo el estado de cada pack y espera perfiles para los huecos. Sin altas identifica una persona
   sintética existente por pack y comprueba su ID al reimportar. No descubre
   personas reales. Se rechazan registros ausentes, ambiguos o sin empresa.
2. En [CRM QA](https://qa-lss.mailerblend.com/linkedin-sourcing), seleccionar
   el módulo LinkedIn, **Leads Pipeline** y abrir con doble clic una ficha
   LSS Research. **Approvals** muestra el borrador y permite revisarlo.
   No abrir perfiles de prueba ni declarar envíos o aceptaciones ficticios.
3. Una aprobación deja la invitación pendiente de actuación humana.
   El usuario registra un envío solo cuando realmente lo ha hecho.
   El estado de relación y el evento de aceptación deben coincidir. Sin
   aceptación se omiten Places, PageSpeed e IA. La ruta posterior del
   workflow usa Places sintético y Gemma real con contrato limitado a
   fixtures. Se separan INVITE y MESSAGE. No existe envío automático.
4. Si el contacto ya tiene borrador, se respeta su contenido y decisión.
   Solo los borradores sintéticos QA416 pendientes pasan a una nueva versión B con evento de revisión.
   Una respuesta real habilita la cualificación humana en Overview.

## Operación restringida a QA

Usar los archivos de esta carpeta en `/opt/lss-qa/commercial`. El script
`deploy.sh` verifica la imagen fijada, respalda la base, siembra los datos
de prueba y aplica el overlay solo a crm-api. `health.sh` recibe la versión
revisada de `../private-https/ct637.conf` por stdin. Valida y recarga nginx
solo ante cambio. Para `ui.sh REVISION` usar el build Vite del commit con
VITE_LSS_MANUAL_PILOT=1, VITE_CRM_UI_RUNTIME_AUTH=1 y VITE_CRM_UI_REVISION igual al SHA completo,
en ui-REVISION, con version.json y runtime-auth.js vacío para el montaje
privado. Scripts de API y UI admiten --rollback (para UI después del SHA).
Para deploy.sh incluir en commercial/ el archivo linkedin_integrity.py de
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

Pendientes de #416 son el contrato de
inferencia para datos no sintéticos, la aceptación verificable y la UAT.
No asociar las empresas del piloto con personas sintéticas.

## Piloto humano en CT637

Profesionales → elegir pack → buscar en LinkedIn y verificar en tu navegador cargo, empresa y encaje → guardar un
perfil /in/ comprobado por pack → Approvals → revisar y aprobar → copiar y
abrir el perfil. Tras el envío personal registrar la acción. En Overview
confirmar la aceptación únicamente al verla en LinkedIn. El alta usa el
importador autenticado y el generador de borradores del workflow en una
transacción. La ejecución de n8n sigue aislada con sus datos sintéticos.
La aceptación humana no certifica entrega externa ni lanza investigación
real. El presupuesto anterior está cerrado. FORTALEZA solo conserva HTTP
400 sin motivo, no repetir la consulta para diagnosticarlo.

B es la presentación predeterminada. Seleccionar C solo para un empresario de Barcelona confirmado. El alta crea el borrador en CRM. El nodo CRM pilot status solo consulta el estado y no contacta a la persona. Las instrucciones y ejemplos posteriores a aceptación de VALUE_PROPS no autorizan inferencia real.
