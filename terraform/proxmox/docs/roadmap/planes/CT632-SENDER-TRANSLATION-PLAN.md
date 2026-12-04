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

El mapa exacto de sobre y la regla de cabecera From actúan en cleanup antes de
encolar mensajes nuevos. El mapa de autorización SMTP valida el remitente
interno antes de esa etapa. La cabecera From contempla la dirección sola y el
formato con nombre que utilizan CRMAPI y GoTrue. Se conservan destinatarios,
Reply-To, cabeceras de mensajes adjuntos, remitentes ajenos y el sobre nulo.
Los mensajes ya encolados conservan su sobre y cabeceras. Los nuevos avisos de
entrega se podrán dirigir al buzón que corresponda al sobre traducido.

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
4. Si hay regresión atribuible al cambio, ejecutar el activador con
   `--rollback RUTA_DE_COPIA` y comprobar el contrato y la cola. La copia
   restaura la configuración aplicada, no reescribe mensajes que ya
   ingresaron a la cola. Conservarla durante la aceptación.
