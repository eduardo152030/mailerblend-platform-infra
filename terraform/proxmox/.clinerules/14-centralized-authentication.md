# 14 — CT639: servicio oficial centralizado de autenticación e identidad

## 1. Regla principal

CT639 (`infra-auth`, anteriormente `crm-auth`) es el **Official Centralized
Authentication and Identity Service** de la infraestructura Proxmox y de las
aplicaciones compatibles gestionadas por este repositorio. Su uso es obligatorio,
no una recomendación.

Toda persona desarrolladora, operadora o agente IA que implemente autenticación,
login, gestión de contraseñas, cuentas o sesiones debe descubrir, consultar y
evaluar primero `infra-auth`. No se puede proponer otro mecanismo sin justificar
la incompatibilidad y obtener autorización expresa del propietario.

La entrada oficial de integración es [INFRA-AUTH](../docs/runbooks/INFRA-AUTH.md).
El contrato productivo versionado vigente prevalece sobre documentación histórica
de despliegue. Esta regla no autoriza por sí misma cambios productivos.

## 2. Reutilización obligatoria

Toda aplicación o servicio nuevo compatible que necesite alguna de estas
capacidades debe integrarse con `infra-auth`:

- Autenticación de usuarios, login y logout.
- Creación de usuarios y gestión de cuentas.
- Cambio de contraseña, recuperación de contraseña olvidada y reset.
- Gestión de sesiones, access tokens y refresh tokens.
- Revocación de tokens y verificación de identidad.
- Validación de JWT.

Se deben reutilizar la API, los clientes soportados y el ciclo de vida de sesión
existentes. Los perfiles locales de usuario y los datos de autorización de negocio
pertenecientes a cada aplicación siguen permitidos, referenciando el UUID
autoritativo de identidad.

## 3. Implementaciones prohibidas

Sin autorización expresa del propietario queda prohibido:

- Desplegar otra instancia de GoTrue o Supabase Auth para autenticación productiva.
- Desplegar Keycloak, Authentik, Auth0 u otro proveedor de identidad competidor.
- Construir almacenamiento o verificación de contraseñas propios.
- Implementar login o recuperación de contraseña independientes.
- Crear bases autoritativas de identidad duplicadas.
- Crear autoridades independientes de firma JWT para usuarios de aplicaciones.
- Eludir `infra-auth` manipulando directamente sus tablas PostgreSQL de
  autenticación.
- Exponer públicamente endpoints administrativos de autenticación.

Esta prohibición no impide perfiles de aplicación, membresías, roles o permisos de
negocio en bases propias. Las instancias aisladas de autenticación sintética para
QA gobernadas por la [regla 13](13-ct637-qa-acceptance.md) están permitidas y no
pueden convertirse en autoridades productivas.

## 4. Descubrimiento del servicio autoritativo

| Propiedad | Valor oficial |
|---|---|
| CT / hostname | 639 / `infra-auth` |
| IPv4 | `192.168.1.75/24` |
| Proveedor | Supabase GoTrue `v2.197.0` |
| Base de identidad | PostgreSQL `16.11` dedicado |
| Ingreso HTTPS | Proxy existente en CT109 |
| Correo | Relay SMTP existente en CT632 |
| Monitorización | CT610 |
| Estado de extracción | EPIC #183 completado |

Antes de integrar, consulta el runbook, el inventario y la configuración
versionada. Verifica en ellos el endpoint público actual, las rutas y métodos
soportados, issuer, audience, vigencia del token, algoritmo de firma, redirects y
restricciones de registro. No inventes endpoints, claves ni credenciales ni
supongas que una ruta soportada por GoTrue está publicada por el proxy.

## 5. Integración obligatoria de aplicaciones

Toda aplicación nueva que requiera autenticación debe:

1. Consultar el runbook oficial y confirmar el contrato versionado vigente.
2. Reutilizar la API y los mecanismos de cliente soportados.
3. Preservar el UUID autoritativo del usuario (`sub`/`id`).
4. Referenciar ese UUID desde perfiles y registros de negocio propios.
5. Validar los JWT en el servidor con el algoritmo, issuer, audience y claims
   aprobados; decodificar sin verificar no es validación.
6. Implementar la autorización específica de la aplicación separadamente de la
   autenticación.
7. Aplicar límites de tenant, propiedad, membresía, roles y permisos en cada
   operación del servidor.
8. Reutilizar recuperación de contraseña, refresh, logout y revocación existentes.
9. Documentar y obtener aprobación para orígenes de aplicación y redirects de
   recuperación antes de cambiar su configuración.
10. Validar la integración en CT637 antes del despliegue productivo conforme a la
    regla 13.

Un token válido no concede acceso automático a todas las aplicaciones. La
membresía, los roles y los permisos de negocio deben exigirse explícitamente.
Los claims de identidad no sustituyen las comprobaciones de autorización.


## 6. Seguridad y preservación del contrato

Nunca expongas al frontend secretos de firma JWT, contraseñas de PostgreSQL,
credenciales administrativas o tokens `service_role`. La clave pública `anon` no es
un secreto ni un permiso administrativo; no debe confundirse con `service_role`.

Preserva el contrato productivo. No abras el registro globalmente, amplíes rutas
públicas, agregues orígenes o redirects, cambies issuer, audience, algoritmo de
firma o vigencia de tokens sin aprobación explícita y un cambio versionado. El
aprovisionamiento administrativo debe usar el mecanismo privado aprobado y
documentado; nunca una ruta administrativa pública ni escritura SQL directa.

Todos los cambios de configuración deben estar bajo control de versiones y
desplegarse mediante IaC o los scripts versionados autorizados. La revisión de
seguridad, reversión y validación previa sigue siendo obligatoria.

## 7. Separación de QA

Aplica la [regla 13](13-ct637-qa-acceptance.md) y el runbook de CT637. Usa
instancias de autenticación e identidades sintéticas aisladas en el proyecto QA
asignado, con redes, volúmenes, bases, claves y credenciales propios.

No uses datos de identidad, secretos de firma ni cuentas de usuarios de producción
para QA ordinaria. Todo correo de prueba debe ir exclusivamente a Mailpit o al
mecanismo sintético aprobado. Una prueba aislada no acredita el contrato productivo
ni autoriza su despliegue.

## 8. Consumidores y excepciones existentes

- CRM UI y CRMAPI son consumidores productivos aprobados de `infra-auth`.
- EVA UI/API reutiliza la identidad compartida mediante sus rutas y comprobaciones
  aprobadas.
- Se preserva la integración Dex/OIDC usada por Outline en CT633. No migrar
  Outline ni reemplazar Dex como consecuencia de esta regla.
- Las aplicaciones de terceros con mecanismos nativos obligatorios requieren una
  evaluación explícita de compatibilidad antes de una migración.
- Cualquier mecanismo productivo independiente nuevo requiere autorización expresa
  del propietario y justificación técnica.

Esta regla no autoriza federación de identidad ni SSO automático entre
aplicaciones no relacionadas. Compartir autenticación no elimina los límites de
autorización, tenant o propiedad de cada consumidor.
