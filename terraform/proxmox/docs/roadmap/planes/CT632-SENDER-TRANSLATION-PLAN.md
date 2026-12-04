# CT632 · Traducción del remitente SMTP externo

04/12/2026 Europe/Madrid. Fase 7 · [Issue #283](https://github.com/eduardo152030/mailerblend-platform-infra/issues/283).
Ronda inicial desde `e7317d7873aec6972c013989daaf92120b22b45b`.
Rama `ops/ct632-sender-translation`, worktree hermano
`../mailerblend-platform-infra-ct632-sender-translation`.

## Evidencia y diseño

El propietario confirmó que el correo externo de #281 mostró el remitente
anterior. La autenticación SMTP identifica la cuenta upstream y Postfix sigue
usando las direcciones del mensaje y del sobre entregados por el consumidor.
Los mapas de reescritura estaban vacíos y el filtro saliente solo eliminaba
trazas de red en Received. La fuente privada y el mapa SASL activo coinciden.
La sonda desde CT632 obtuvo TLS 1.3, AUTH 235 y MAIL FROM 250 para la cuenta nueva.

Postfix conserva la autorización SMTP del sobre original. Un Milter local,
alojado en el servicio de políticas existente y habilitado solo en submission,
vincula el From protegido al sobre original autenticado antes de autorizar su
traducción. Rechaza el From nuevo directo, así como el From anterior cuando el
sobre difiere. El mapa exacto de sobre actúa en cleanup. Se preservan
destinatarios, Reply-To, cabeceras adjuntas, remitentes ajenos y el sobre nulo.
Los mensajes ya encolados conservan su sobre y cabeceras. Los nuevos DSN pueden
dirigirse al buzón nuevo por el cambio del sobre. Las respuestas siguen el
Reply-To legítimo original si el mensaje lo incluye.

El Milter usa el paquete `python3-milter` y escucha solo en loopback.
El mismo servicio sigue atendiendo cuotas en su puerto y base existentes.
La primera activación puede reiniciar ese servicio local para cargar la
política. Postfix aplica fallo temporal si el Milter no está disponible.

DNS consultado en solo lectura el 04/12/2026. SPF de sistenovo.es incluye
`spf.webapps.net` con `~all` y DMARC está en `p=none` (monitorización).
El selector observado en el mensaje, `key-nomi001`, publica un CNAME hacia
el selector del proveedor, que devuelve el TXT DKIM.

## Activación y aceptación

1. Completar Mailpit en CI, revisión independiente reforzada y aceptación
   explícita del SHA revisado. Capturar contrato interno, cola y alertas.
2. Aplicar [activate-sender-translation.sh](../../../services/infra-mail/activate-sender-translation.sh)
   con la política local y el mapa de sobre del SHA integrado, solo en CT632 por PVE
   con SSH estricto. Guardar la ruta de reversión. El procedimiento valida
   Postfix y lo recarga. Verificar el contrato SMTP, CRMAPI, GoTrue, cola y
   Prometheus según el [runbook](../../runbooks/INFRA-MAIL.md). Repetir
   la aplicación y exigir que no haya recarga.
3. Enviar el único mensaje de prueba autorizado. Registrar ID de cola, DSN
   y aceptación upstream. El propietario debe confirmar el nuevo From en
   el buzón. Verificar SPF, DKIM y DMARC con las cabeceras recibidas.
4. El operador autorizado de CT632 excluye cualquier cambio concurrente de
   Postfix y conserva el snapshot. Si fallan TLS, AUTH, la entrega, el contrato
   de consumidores, o aparecen diferidos o alertas atribuibles al cambio,
   ejecutar el activador con `--rollback RUTA_DE_COPIA`. El activador compara
   las huellas posteriores de la configuración y del código local. Si hay
   divergencia o falta la evidencia de aplicación por interrupción abrupta,
   detenerse e inspeccionar el snapshot y el estado efectivo con el operador
   antes de restaurar. Verificar Postfix, cuotas, consumidores y cola tras
   revertir. Los mensajes ya encolados conservan los datos con los que
   ingresaron. El paquete local puede quedar instalado tras la reversión.


## Cierre operativo · 04/12/2026 Europe/Madrid

Fase 7 · **DONE**. El [PR #284](https://github.com/eduardo152030/mailerblend-platform-infra/pull/284)
se integró como `dd31326214fb93848cfad1cf4fb926915155f670`. Se verificaron
CRMAPI, GoTrue, cuotas, idempotencia, cola y monitorización tras aplicar
exclusivamente en CT632. El único mensaje autorizado, ID de cola
`4E4C420501`, obtuvo DSN `2.0.0` y el propietario confirmó recepción a las
14:25:05 CET. From y Return-Path mostraron `info@sistenovo.es`.
SPF, DKIM (`key-nomi001`), DMARC y Microsoft Composite Authentication
resultaron PASS. Microsoft clasificó el mensaje como Junk Email
(SCL 5, dest:J, BCL 0). La colocación en bandeja principal falló para este
mensaje y queda registrada como limitación residual de entregabilidad.
La causa de la clasificación sigue indeterminada.
[Evidencia revisada](https://github.com/eduardo152030/mailerblend-platform-infra/issues/283#issuecomment-7412931917).

## Referencias de dominio · diagnóstico en solo lectura

| Referencia | Control y decisión |
|---|---|
| EHLO saliente e identidad en Received | CT632 usa `smtp_helo_name = nucleotecnologico.es`. El instalador y el activador histórico de cabeceras fijan el valor. El upstream copia ese saludo en su propia traza Received. Una armonización posterior podría cambiar solo ese parámetro en ambas rutas versionadas, previa validación de un FQDN autorizado que identifique el relay y que acepte el proveedor. El dominio raíz `sistenovo.es` resolvió a las direcciones del sitio web y no se identificó un FQDN SMTP adecuado en las consultas de `mail.sistenovo.es` y `smtp.sistenovo.es`. |
| Message-ID del correo de aceptación | El script de la prueba generó el identificador con el dominio del remitente interno. CT632 conservó la cabecera. Los trabajadores de notificaciones y tareas de CRM también generan IDs estables a partir de su remitente interno, incluidos los reintentos. Conservar esos IDs y su dominio actual. Si se armoniza por marca, hacerlo en la generación de nuevos mensajes del consumidor y preservar los IDs ya asignados. |
| GoTrue | El cliente directo de GoTrue v2.197.0 configura el From y puede copiar cabeceras suministradas, pero su código y la biblioteca SMTP no generan por defecto un Message-ID con el dominio legado. La prueba aceptada salió con la identidad CRMAPI. El dominio efectivo de Message-ID en mensajes de GoTrue queda sin evidencia de entrega propia en este cierre. |
| Reply-To, URLs y trazas | CT632 conserva Reply-To y el contenido. Un Reply-To legado que aporte un consumidor seguiría visible. Los hosts públicos configurados para los enlaces de CRM y GoTrue usan `infra-svc01.mailerblend.com`. Los datos históricos de Received del proveedor se conservan. El mapa de remitentes interno usa deliberadamente la dirección anterior, y en la prueba el From y Return-Path externos ya mostraron la nueva. |

Mantener en producción la configuración aceptada. La única propuesta
mínima, si se requiere alinear la identidad visible del salto SMTP, es
validar primero un FQDN propio del relay y modificar `smtp_helo_name` en
una intervención separada. No hay evidencia que vincule esa referencia
ni el dominio de Message-ID con SCL 5.
[RFC 5321 §4.1.1.1](https://www.rfc-editor.org/rfc/rfc5321.html#section-4.1.1.1)
y [RFC 5322 §3.6.4](https://www.rfc-editor.org/rfc/rfc5322.html#section-3.6.4)
documentan el propósito de esos campos.
[Fuente GoTrue v2.197.0](https://github.com/supabase/auth/blob/v2.197.0/internal/mailer/mailmeclient/mailmeclient.go)
y [biblioteca SMTP](https://github.com/go-gomail/gomail/blob/81ebce5c23df/writeto.go).
