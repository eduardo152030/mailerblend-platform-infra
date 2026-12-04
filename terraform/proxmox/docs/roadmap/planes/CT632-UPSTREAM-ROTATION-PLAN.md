# CT632 · Rotación de la cuenta SMTP upstream

04/12/2026 Europe/Madrid. Fase 7 · [Issue #281](https://github.com/eduardo152030/mailerblend-platform-infra/issues/281).
Ronda inicial desde `ece4da8bd530c30d801c3a28e68a7e11ef33777a`.
Rama `ops/ct632-upstream-rotation` en el worktree hermano
`../mailerblend-platform-infra-ct632-upstream-rotation`.

El propietario autoriza la rotación exclusivamente en CT632 y con el proveedor
actual. La integración exige revisión independiente reforzada y aceptación
expresa del SHA revisado. La prueba externa exige autorización para un buzón controlado.

## Evidencia previa

CT632 está activo. Postfix, Dovecot, el servicio de cuotas y el timer de cola
están activos. Cola inicial de cero mensajes. Con TLS implícito en 465 el
certificado y el hostname del upstream se validaron con TLS 1.3. La cuenta
nueva recibió AUTH 235 y el remitente interno recibió MAIL FROM 250. La
sonda cerró la transacción con RSET antes de RCPT TO o DATA. Cabecera From,
alineación SPF, DKIM y DMARC y recepción quedan pendientes de prueba
controlada. No se propone reescritura con la evidencia actual.

## Activación y reversión

1. Revisar y aprobar el SHA. Ejecutar el ensayo Mailpit versionado en
   [infra-mail](../../../services/infra-mail/README.md) con datos sintéticos.
   Capturar el estado de cola y alertas y una huella privada del contrato
   interno. Una huella del material interno no debe publicarse.
2. Pasar la entrada privada `Email` y `Pass` por stdin a
   [rotate-upstream.py](../../../services/infra-mail/rotate-upstream.py),
   ejecutado como root en CT632 mediante el acceso estricto a Proxmox.
   Ejecutar la versión revisada. El script valida y actualiza los mapas
   SASL existentes, registra el identificador de copia privada y recarga
   Postfix. Conservar el identificador para reversión.
3. Probar nuevamente TLS y AUTH, comprobar que el contrato interno y
   el mapa de remitentes mantienen sus huellas, verificar CRMAPI y GoTrue,
   cola, métricas y alertas. Ejecutar otra vez con la misma entrada y
   verificar que no hay recarga. Seguir el [runbook](../../runbooks/INFRA-MAIL.md)
   para las comprobaciones del contrato y de monitorización.
4. Si falla la aplicación, la utilidad intenta restaurar y recargar los
   mapas anteriores. Si falla la aceptación o aparece una regresión
   atribuible al cambio, ejecutar la misma utilidad en CT632 con
   `--rollback ROTATION` y la copia identificada al aplicar. Comprobar
   Postfix, autenticación anterior y cola. CT632 conserva ambas copias privadas.
5. Con el cambio aceptado y las credenciales custodiadas en el mecanismo
   privado, eliminar la entrada temporal local. Registrar el resultado en
   el issue. La aceptación del upstream y la recepción se registran por
   separado.
