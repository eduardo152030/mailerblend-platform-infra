# Sistenovo R2 · QA de captación a CRM

La topología CT103/AWS QA descrita aquí es evidencia histórica de R2. Para
Attribution V1, CT637 es el entorno integrado oficial según el
[plan vigente](SISTENOVO-ATTRIBUTION-PLAN.md#qa-oficial-y-niveles-de-evidencia)
y el [PR #130 integrado](https://github.com/eduardo152030/mailerblend-platform-infra/pull/130).

30/11/2026 Europe/Madrid. Fase 7, IN PROGRESS. Rama test/sistenovo-r2-qa,
worktree /tmp/sistenovo-r2-qa, base c02626b4b564b83c8f7eaccd78b1e260b3fd59ba.
[Issue #109](https://github.com/eduardo152030/mailerblend-platform-infra/issues/109).
[Plan maestro](https://github.com/eduardo152030/mailerblend-platform-infra/pull/117).

## Topología y límites

- Sitio React/Vite desde el repo p-ginas-encantadoras-276855f0, inicialmente
  en la revisión pública edba19055122770ee78273ee29695764d1a0ce53. Activar
  un build QA versionado con endpoint VITE_LEADS_API_URL explícito y sin
  destinos de analítica real. Revisar todos los píxeles, eventos de éxito y
  la carga de scripts antes de publicar la preview.
- Pila CDK QA independiente. API Gateway REST con stage qa, Lambda con
  funciones, logs, secreto de ingesta y origen CORS propios. Sin export ni
  reemplazo de recursos prod. CRM_API_BASE debe apuntar al router QA y SMTP
  debe usar exclusivamente un buzón de pruebas. Deshabilitar el correo de
  Lambda en el primer ensayo si todavía no existe un relay QA accesible
  desde AWS y registrar ese criterio como pendiente.
- CRMAPI, UI, GoTrue y worker con sus imágenes por digest. PostgreSQL nuevo
  y vacío, con migraciones del CRM verificadas contra el catálogo de
  producción. Prohibido clonar o conectar producción, usar snapshots o
  importar seeds de cliente. Crear volúmenes, DSN, roles y claves QA desde
  cero. El ensayo GoTrue existente aporta un patrón para PostgreSQL,
  GoTrue y Mailpit con red interna.
- El CT 9618 está reservado al ensayo de recuperación, conserva servicios
  restaurados con la dirección interna de CT 618 y no sirve como base de
  datos sintética. Conservar su aislamiento. Propuesta para reutilizar
  capacidad sin crear CT: ejecutar un proyecto Compose QA en el Docker de
  CT 103 tras verificar recursos y publicar un vhost QA separado por IaC
  en el proxy existente. Permitir únicamente las rutas QA necesarias desde
  Lambda y el acceso privado de operadores a UI, auth y Mailpit. PostgreSQL
  no tiene puerto publicado. Confirmar DNS, TLS, ruta Lambda → CRMAPI,
  política de acceso y autorización del workflow antes de aplicar.
- Mailpit para recuperación de contraseña y avisos, sin forwarding.
  Credenciales y destinatarios sintéticos. Credenciales de usuario y
  administrador entregadas por el canal interno de secretos. Sin exportador
  publicitario ni credenciales de ads. Egress restringido, con registro
  verificable de que no se alcanzan destinos comerciales.

## Orden de implementación

1. PR backend de pila QA con sufijos y valores obligatorios sin fallback a
   prod. Sintetizar ambas pilas y probar que los IDs de prod permanecen
   iguales. Acreditar CDK diff y configuración de la API Gateway QA.
2. PR infra Compose y proxy. Probar desde BD vacía que las migraciones se
   aplican sin datos personales y que la segunda aplicación es idempotente.
   Crear roles QA y verificar que las credenciales de prod no son válidas.
3. PR del sitio para build QA con destino explícito y analítica aislada.
   Probar que falla el build cuando falta el endpoint QA. Verificar en
   browser la URL de cada POST de ingesta sin sustituir respuestas.
4. Ejecutar Playwright real con matriz de auditoría, UUID distinto por
   prueba y verificación SQL de solo lectura por el identificador sintético.
   Usar X-Request-Id cuando lo permita el cliente y conservar los metadatos
   de AWS. Mientras R3 no persista esa cabecera, correlacionar los IDs de
   la respuesta con email sintético y UUID incluido en el mensaje.
5. Verificar la UI autenticada, los avisos en Mailpit y la ausencia de
   entregas de publicidad. Repetir R8 con la imagen candidata y GoTrue.
   Comprobar login real, admin/usuario, recuperación por correo, logout,
   cambio de espacio y dashboard con tarjetas cargadas desde API.
   La sesión actual usa persistSession:false. Medir qué ocurre al recargar
   y registrar la expectativa aprobada antes de cambiar esa política.

## Criterio por caso

- Captura de navegador con servicio, detalle, tamaño, fecha, procedencia,
  consentimiento y confirmación. Registrar perfil, commit del sitio,
  IDs de API Gateway y Lambda, respuesta y tiempo.
- Una fila de contacto, formulario, atribución cuando proceda, oportunidad
  cuando corresponda, detalle de clasificación, prioridad, acción y
  eventos de historial relacionados. El contenido debe coincidir con el
  fixture. Verificar score del intake y breakdown por separado del campo
  contactos.lead_score. Una respuesta 200 solo acredita transporte.
- Captura del formulario, contacto u oportunidad en CRM autenticado por
  UUID. Abrir desde el acceso normal. Para rol usuario, comprobar que no
  tiene ajustes administrativos. Para admin, comprobar acceso a
  notificaciones y distinguir estado de carga, datos y ausencia de datos.
- Verificar en Mailpit el correo esperado por cada flujo habilitado y
  capturar cabeceras de evidencia redactadas. Los clicks sintéticos
  prueban persistencia sin entrega a campañas. Cubrir sin UTM, UTM sin
  click y los cuatro click IDs, con fallos y no cualificados esperados.

## Puertas, recuperación y estado de esta ronda

Antes de ejecutar confirmar que frontend, Gateway, CRM, PostgreSQL,
autenticación y SMTP pertenecen al namespace QA. Registrar ARN/ID del
Gateway, rama de preview, digests de imágenes y migraciones, nombre de
BD y volúmenes, toggles de correo y evidencia de salida publicitaria
bloqueada. Cancelar ante cualquier destino prod o manifest incompleto.

Aplicar y revertir mediante IaC. Si falla aislamiento o TLS, retirar
solo la exposición QA. Conservar la DB sintética de la ronda hasta
exportar evidencia y aplicar la retención acordada. Nunca reutilizar
secretos, volúmenes ni rutas prod para acelerar el ensayo.

Esta ronda acredita el diseño y las dependencias. La compatibilidad R1
se verifica primero con catálogo real y fixtures sintéticos. El E2E queda
pendiente de la pila CDK QA, migración inicial del Compose y ruta TLS
dedicada. Ningún replay simulado cuenta como aceptación.

## Ensayo de componentes · 30/11/2026

Se ejecutó el Compose versionado de CRM Auth en un proyecto temporal de
CT 103. PostgreSQL, GoTrue y Mailpit usaron secretos sintéticos, red interna
y cero puertos publicados. El cliente de prueba se ejecutó en esta red.
Pasaron alta sintética, login, TTL, refresh, logout, rechazo del refresh
revocado, recepción en Mailpit, enlace de verificación y cambio de
contraseña. El proyecto y sus volúmenes temporales se retiraron al salir.
Este ensayo no verifica la UI, el CRMAPI, API Gateway ni el circuito R2.
