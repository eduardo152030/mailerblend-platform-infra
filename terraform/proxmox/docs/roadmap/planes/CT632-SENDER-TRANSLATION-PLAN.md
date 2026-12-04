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
`spf.webapps.net` con `~all`. DMARC está en `p=none` (monitorización).
Los selectores candidatos default, selector1 y selector2 no publican TXT.
Quedan pendientes el selector real, la firma y la alineación del mensaje.
El [proveedor](https://www.nominalia.com/help/dns-email-como-crear-registros-spf-dkim-y-dmarc/)
documenta la activación de DKIM por dominio.

## Activación y aceptación

1. Completar Mailpit en CI, revisión independiente reforzada y aceptación
   explícita del SHA revisado. Capturar contrato interno, cola y alertas.
2. Aplicar [activate-sender-translation.sh](../../../services/infra-mail/activate-sender-translation.sh)
   y sus dos mapas desde el SHA integrado, exclusivamente en CT632 por PVE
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
