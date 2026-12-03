# Fase 7 · Solicitud de autorización de ejecución #188

**Propuesta pendiente de aprobación.** [Issue #188](https://github.com/eduardo152030/mailerblend-platform-infra/issues/188) ·
[ADR](INFRA-AUTH-ADR-PROPOSAL.md) · [Compatibilidad #187](INFRA-AUTH-187-CONSUMER-VALIDATION.md).

El [procedimiento y preflight](INFRA-AUTH-188-CUTOVER.md) concretan
artefactos, fallos de preflight y propuestas de ventana/reversión. La
solicitud es condicional a resolver direccionamiento, recuperación
vigente, consumidores y sondeo privado. El criterio de detener solo
GoTrue legado, en vez de todo CT618, requiere aceptación explícita.

## Datos que debe aprobar el propietario

- Ventana de corte y de reversión en Europe/Madrid, responsables de CRM,
  plataforma, PVE y observabilidad, y canal de decisión go/no-go.
- SHA exacto del PR de corte tras revisión reforzada, artefactos/versiones
  de migración, destino CT639, cambios precisos de upstream y de ACL/TLS
  y procedimiento de reconciliación reversible.
- Autorización explícita de congelación y transferencia de identidades,
  escritura en CT639, cambio CT109 y prueba controlada con CT618 detenido.
  Definir duración máxima y responsable de reactivar CT618.
- Criterio de aceptación para entrega SMTP externa. La prueba #187 llegó
  hasta MAIL FROM y verificó recuperación por Mailpit. Si #188 exige
  entrega externa, autorizar un buzón controlado y método de confirmación.

## Puertas de ejecución

1. #184–#187 aceptados e integrados. Cerrar identificación de consumidores
   externos y nativos con sus dueños, SQL dinámico, tareas programadas y
   dependencias indirectas de aprovisionamiento. Confirmar configuración
   de CA/SMTP, ACL de red aprobadas, salud y ausencia de anomalías.
2. Verificar los medios de recuperación existentes y aprobados para el
   corte y su restaurabilidad. Si no existen o son insuficientes, parar y
   elevar la decisión. Esta solicitud no incluye implementar backups ni DR.
3. Congelar mutaciones en origen y comprobar el inventario/catálogo auth.
   Medir el último delta, transferirlo con controles de integridad y
   verificar UUID, roles, sesiones, revocaciones y ausencia de duplicados.
   Mantener un solo escritor en cada paso.
4. Validar sintaxis, TLS y proxy, conservar la configuración previa de
   CT109 y conmutar solo las rutas CRM de autenticación autorizadas.
   Observar login, refresh, reset, propiedad, 401/403, métricas y alertas
   según los SLO del ADR. Verificar independencia solo en la ventana de
   parada explícitamente autorizada y volver a comprobar CT618 al arrancar.
5. Abortar ante fallo de identidad, aislamiento, permisos, salud, integridad
   o telemetría. Si hubo escrituras en destino, congelar, reconciliar el
   delta al origen y verificarlo antes de devolverle el rol de escritor.
   Restaurar el upstream, confirmar el contrato y documentar tiempos.
   Preservar cero pérdida de mutaciones confirmadas en corte o reversión
   y medir contra el RTO de 30 minutos del ADR.

La decisión debe identificar el SHA, la ventana, las personas responsables,
las operaciones expresamente autorizadas y los riesgos residuales. La
retirada de legado corresponde a #189. Dex y Outline se conservan.
