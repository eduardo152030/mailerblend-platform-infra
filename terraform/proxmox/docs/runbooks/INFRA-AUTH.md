# INFRA-AUTH · integración oficial con CT639

Estado: runbook oficial de integración, derivado de la decisión arquitectónica del
propietario y de la [regla 14](../../.clinerules/14-centralized-authentication.md).
Seguimiento: [#274](https://github.com/eduardo152030/mailerblend-platform-infra/issues/274).
No autoriza cambios productivos por sí solo.

## 1. Propósito y arquitectura

CT639 `infra-auth` centraliza autenticación, identidad, contraseñas y sesiones de
aplicaciones compatibles. Las aplicaciones conservan sus perfiles, membresías,
roles y datos de negocio, pero no crean otra autoridad de identidad ni almacenan
contraseñas.

Flujo productivo:

```text
CRM UI / EVA UI
      │ HTTPS + Bearer
      ▼
CT109 · proxy TLS y allowlist de rutas
      │ HTTP privado hacia 192.168.1.75:18090
      ▼
CT639 · GoTrue v2.197.0 ── PostgreSQL 16.11 dedicado
      │                         ▲
      ├── CT632 · SMTP 587 + STARTTLS
      └── CT610 · exporters, sonda privada, Prometheus/Grafana
```

La base PostgreSQL y las rutas administrativas de GoTrue permanecen privadas. El
tráfico de aplicaciones no accede directamente a PostgreSQL. La separación entre
autenticación y autorización es obligatoria: un JWT válido no concede por sí solo
acceso a una aplicación, tenant u objeto.

## 2. Descubrimiento productivo

| Propiedad | Contrato vigente |
|---|---|
| CT / hostname / IPv4 | 639 / `infra-auth` / `192.168.1.75/24` |
| Endpoint público de API | `https://infra-svc01.mailerblend.com/auth/v1` |
| URL base para `supabase-js` | `https://infra-svc01.mailerblend.com` |
| Issuer (`iss`) | `https://infra-svc01.mailerblend.com/auth/v1` |
| Audience (`aud`) | `authenticated` |
| Algoritmo | `HS256`, verificación simétrica en backend |
| Access token | JWT; `GOTRUE_JWT_EXP=120` (120 segundos) |
| Claims mínimos de backend | `exp`, `iss`, `aud`, `sub`; exigir también `role=authenticated` |
| Identidad autoritativa | UUID de `sub` y del campo `id` de `/user` |
| Registro público | Deshabilitado: `GOTRUE_DISABLE_SIGNUP=true` |
| Redirect de recuperación aprobado | `https://infra-svc01.mailerblend.com/restablecer` |

Fuentes versionadas del contrato: [Compose base](../../services/infra-auth/compose.yml),
[overlay de corte](../../services/infra-auth/compose.cutover.yml),
[inventario](../../inventory/services/infra-auth.yml),
[rutas de CT109](../../scripts/infra-auth/cutover-188.py) y
[validación CRMAPI](../../services/infra-composable-crm/api/app/core/crm_access.py).
La aceptación del corte consta en [PR #270](https://github.com/eduardo152030/mailerblend-platform-infra/pull/270)
y la retirada del legacy en [PR #271](https://github.com/eduardo152030/mailerblend-platform-infra/pull/271)
y [PR #273](https://github.com/eduardo152030/mailerblend-platform-infra/pull/273).
El contrato vigente prevalece sobre los documentos del perfil aislado inicial.

## 3. API pública soportada

CT109 publica exactamente estas rutas; los demás métodos y el resto de `/auth/`
devuelven denegación o 404. Los query strings indicados forman parte del uso de la
ruta `token`, no crean endpoints adicionales.

| Ruta pública | Método | Uso |
|---|---|---|
| `/auth/v1/token?grant_type=password` | POST | Login con email y contraseña |
| `/auth/v1/token?grant_type=refresh_token` | POST | Renovar sesión con refresh token |
| `/auth/v1/user` | GET | Obtener la identidad del Bearer actual |
| `/auth/v1/user` | PUT | Cambiar contraseña/datos permitidos con Bearer |
| `/auth/v1/logout` | POST | Logout y revocación de la sesión refresh |
| `/auth/v1/recover` | POST | Solicitar correo de recuperación |
| `/auth/v1/verify` | GET | Verificar el enlace de correo y volver al redirect permitido |

No están publicados `/signup`, `/admin/*`, `/health`, discovery OIDC ni JWKS. No
se debe enlazar una aplicación a esas rutas ni asumir que una capacidad interna de
GoTrue es pública. La recuperación usa `verify` con registro de acceso desactivado
para evitar escribir tokens en logs del proxy.

La clave pública `anon` se entrega como configuración pública del cliente y se usa
como `apikey` mediante el SDK. No es `service_role` ni sustituye el Bearer del
usuario. No se publican secretos de firma, base de datos, SMTP o administración.

## 4. Orígenes y alcance para consumidores

- CRM usa el origen `https://infra-svc01.mailerblend.com` y las cinco ubicaciones
  exactas de CT109; `token` admite login y refresh y `user` admite GET/PUT.
- EVA UI usa `https://infra-eva-ui.mailerblend.com/auth/v1/token` y `/logout`
  mediante su [proxy same-origin](../../services/infra-eva-assistant-bot/edge/web-vhost.conf),
  que reenvía solo POST al origen oficial. EVA API consulta `/auth/v1/user` en el
  endpoint oficial.
- Que un origen tenga proxy no aprueba redirects de recuperación ni rutas nuevas.
  Cada origen, redirect y ruta adicional requiere revisión y cambio IaC autorizado.

## 5. Integración frontend

Usa `@supabase/supabase-js` y el patrón de
[`crm-session.ts`](../../services/infra-composable-crm/compose/crm-ui/crm-core-main/src/lib/crm-session.ts).
El siguiente fragmento usa deliberadamente un placeholder público; no contiene una
clave real:

```ts
import { createClient } from "@supabase/supabase-js";

const publicAnonKey = import.meta.env.VITE_INFRA_AUTH_ANON_KEY as string;
export const identity = createClient(
  "https://infra-svc01.mailerblend.com",
  publicAnonKey,
  { auth: {
      persistSession: false,
      autoRefreshToken: true,
      detectSessionInUrl: false,
  } },
);
```

Antes de usar otro origen frontend, completa el onboarding y la aprobación de
origen/rutas. No pongas `service_role` ni el secreto HS256 en variables `VITE_*`,
bundles, HTML o almacenamiento del navegador. Con `persistSession:false`, como en
CRM, la sesión vive en memoria y una recarga exige login salvo que se diseñe y
apruebe otro almacenamiento seguro.

### Login

Derivado de [`LoginPage.tsx`](../../services/infra-composable-crm/compose/crm-ui/crm-core-main/src/pages/LoginPage.tsx):

```ts
const { data, error } = await identity.auth.signInWithPassword({ email, password });
if (error) {
  // Mensaje genérico; no revelar si la cuenta existe ni registrar credenciales.
  throw new Error("No se pudo iniciar sesión");
}
const userUuid = data.user.id;
const accessToken = data.session.access_token;
```

Envía a las APIs propias `Authorization: Bearer ${accessToken}`. No uses el email
como clave autoritativa ni confíes en un UUID enviado por el navegador sin
contrastarlo con el token.

### Refresh token

CRM deja la renovación al SDK con `autoRefreshToken:true` y obtiene la sesión
vigente antes de llamar a CRMAPI:

```ts
const { data: { session }, error } = await identity.auth.getSession();
if (error || !session) throw new Error("Sesión requerida");
const response = await fetch("/api/recurso", {
  headers: { Authorization: `Bearer ${session.access_token}` },
});
```

Conserva siempre la sesión completa devuelta por una renovación: el refresh token
puede rotar. Usa una única instancia del cliente para serializar renovaciones y no
reintentes indefinidamente un refresh rechazado. Para una renovación manual, el
mecanismo soportado es:

```ts
const { data, error } = await identity.auth.refreshSession({
  refresh_token: session.refresh_token,
});
if (error) throw new Error("Sesión expirada; inicia sesión de nuevo");
session = data.session!;
```

Nunca registres access o refresh tokens. Un access token JWT puede seguir siendo
válido hasta su `exp`; el logout y la revocación del refresh no convierten la
validación JWT local en una lista de revocación instantánea.

### Logout y revocación

Derivado del `signOut()` de CRM y del proxy de EVA:

```ts
const { error } = await identity.auth.signOut();
// Descartar la sesión y los datos privados cacheados aunque falle la red.
```

`signOut()` usa `POST /logout` para revocar la sesión refresh en el servidor y
limpiar el cliente. Limpia también cachés de consultas y estado privado al cambiar
de identidad. En el flujo de recuperación, CRM usa `signOut({scope:"local"})` tras
cambiar la contraseña para descartar la sesión temporal del enlace; no es un
substituto del logout global ordinario.

## 6. Recuperación y cambio de contraseña

### Contraseña olvidada

1. El usuario solicita recuperación con
   [`resetPasswordForEmail`](../../services/infra-composable-crm/compose/crm-ui/crm-core-main/src/pages/RequestPasswordResetPage.tsx):

   ```ts
   await identity.auth.resetPasswordForEmail(email, {
     redirectTo: "https://infra-svc01.mailerblend.com/restablecer",
   });
   // Mostrar la misma respuesta exista o no la cuenta.
   ```

2. GoTrue envía el correo mediante CT632. `GET /auth/v1/verify` valida el enlace y
   redirige únicamente al destino permitido. No habilites comodines ni un
   `redirectTo` arbitrario.
3. La página `/restablecer` recibe una sesión de recuperación en el fragmento. CRM
   la instala con `setSession`, elimina el fragmento del historial y actualiza la
   contraseña, como muestra
   [`UpdatePasswordPage.tsx`](../../services/infra-composable-crm/compose/crm-ui/crm-core-main/src/pages/UpdatePasswordPage.tsx):

   ```ts
   const { error: sessionError } = await identity.auth.setSession({
     access_token: recoveryAccessToken,
     refresh_token: recoveryRefreshToken,
   });
   if (sessionError) throw sessionError;
   const { error } = await identity.auth.updateUser({ password: newPassword });
   await identity.auth.signOut({ scope: "local" });
   ```

No pongas tokens en query params propios, analítica o logs. La entrega externa de
SMTP está **NOT VERIFIED** y tiene riesgo aceptado; no anuncies entrega garantizada.

### Cambio con sesión autenticada

Para un usuario ya autenticado se reutiliza `PUT /auth/v1/user` mediante
`identity.auth.updateUser({password:newPassword})`. La aplicación debe exigir una
sesión válida, limpiar el valor del formulario y manejar errores sin revelar
secretos. No se implementa verificación de contraseñas en la aplicación ni se
escribe en `auth.users`.

## 7. Aprovisionamiento privado de usuarios

El registro público está cerrado. El mecanismo versionado aprobado es
[`bootstrap.py`](../../services/infra-composable-crm/compose/crm-auth/bootstrap.py),
ejecutado por un operador autorizado dentro del invitado verificado `infra-auth`.
El script:

- comprueba hostname y resuelve la IP privada de `infra-auth-auth-1` en
  `infra-auth_default`; no usa el proxy público;
- recibe la configuración sensible por `stdin`, genera en memoria un token
  administrativo HS256 de 120 segundos y no lo imprime;
- consulta `/admin/users` solo en la red Docker privada;
- está limitado actualmente a comprobar el único operador CRM migrado, su estado,
  rol e inicio de sesión; exige exactamente una coincidencia;
- admite `--ct639 --dry-run` para verificar sin provisionar, y no es una API de
  autoservicio ni un mecanismo genérico de altas.

Usa primero dry-run y conserva la configuración fuera de Git con permisos
privados. No pongas JSON, contraseñas o claves en argumentos, historial de shell o
logs. Cualquier alta distinta, cambio de roles o ampliación a otra aplicación
requiere modificar y revisar el mecanismo privado versionado, probarlo en CT637 y
obtener autorización específica. No se permite publicar `/admin/users`, usar
`service_role` desde un frontend ni insertar/actualizar tablas `auth.*` con SQL.

## 8. Validación JWT en backend

### Validación local del JWT: patrón CRMAPI

CRMAPI fija algoritmo, issuer y audience y exige claims en
[`crm_access.py`](../../services/infra-composable-crm/api/app/core/crm_access.py).
Patrón equivalente con PyJWT:

```python
import os
from uuid import UUID
import jwt

claims = jwt.decode(
    access_token,
    os.environ["INFRA_AUTH_JWT_SECRET"],
    algorithms=["HS256"],
    issuer="https://infra-svc01.mailerblend.com/auth/v1",
    audience="authenticated",
    options={"require": ["exp", "iss", "aud", "sub"]},
)
subject = UUID(claims["sub"])
if claims.get("role") != "authenticated":
    raise ValueError("Se requiere un token de usuario")
```

El secreto de verificación solo vive en backends aprobados. Rechaza cualquier
algoritmo no esperado, issuer/audience distintos, UUID inválido o token caducado;
no uses `jwt.decode` sin verificación ni confíes en el payload por estar en
formato JSON. Actualmente no hay JWKS público para este contrato simétrico.

### Verificación de identidad mediante GoTrue: patrón EVA

EVA evita distribuir el secreto a ese consumidor y valida el Bearer con una
petición server-side a `GET /auth/v1/user` en
[`ui_session_routes.py`](../../services/infra-eva-assistant-bot/compose/api/api/ui_session_routes.py).
Después convierte `id` a UUID y exige que coincida con su único sujeto permitido;
401/403 de GoTrue se tratan como sesión inválida y un fallo del servicio como 503.
No se sigue una redirección ni se acepta un identificador aportado por el cliente.

Ambos patrones son server-side. La elección para otro consumidor debe quedar
revisada: validación local exige custodia segura del secreto; introspección `/user`
exige disponibilidad de CT639, timeout acotado y tratamiento fail-closed.

## 9. UUID, propiedad, roles y tenants

- Conserva `sub` como UUID inmutable. Un cambio de email no cambia la identidad.
- Guarda ese UUID en perfiles y registros propios como referencia lógica; no crees
  una copia de contraseñas ni una base de identidad autoritativa paralela.
- Deriva propietario y tenant del contexto validado del servidor. Nunca aceptes
  `owner_id`, `tenant_id` o roles del body/query sin comprobarlos.
- Aplica filtros de tenant/propiedad en lectura y escritura y deniega por defecto.
  Devuelve 401 si falta autenticación válida y 403 si la identidad carece de
  permiso; evita revelar objetos de otros tenants.
- CRM demuestra la separación con `CRMAccess`: tras validar el JWT comprueba
  proyectos, modos `viewer/editor`, particiones de gasto y propiedad. Sus grants
  firmados de `app_metadata` son administrados privadamente; `user_metadata`
  editable no es una fuente de autorización.
- EVA añade una allowlist de sujeto además de validar el token. Este control es
  específico de EVA y no se extiende automáticamente a otra aplicación.

Cada aplicación define su membresía y autorización. Un rol de CRM no concede
acceso a EVA ni viceversa. Si los roles viven en una base local, el UUID une la
identidad con ese registro, pero toda mutación sigue exigiendo autorización del
servidor.

## 10. Redirects y orígenes

La configuración productiva fija:

```text
GOTRUE_SITE_URL=https://infra-svc01.mailerblend.com
GOTRUE_URI_ALLOW_LIST=https://infra-svc01.mailerblend.com/restablecer
```

No hay wildcard. Para otra aplicación documenta origen HTTPS, rutas proxy,
redirect exacto y propietario; prueba denegación de destinos ajenos en CT637 y
solicita aprobación antes de editar Compose o CT109. `SITE_URL`, allowlist de
redirects, CORS y ubicaciones Nginx son controles distintos: configurar uno no
habilita ni sustituye los demás.

## 11. Gestión de secretos y datos sensibles

- Frontend: únicamente URL pública y clave `anon`; nunca secreto JWT,
  `service_role`, DSN, contraseña PostgreSQL/SMTP o credenciales administrativas.
- Backend: secretos mediante el almacén y archivos privados aprobados, fuera de
  Git, con permisos mínimos y sin incluirlos en imágenes o logs.
- No copies configuración productiva a CT637. Usa claves, cuentas y bases nuevas
  sintéticas para cada proyecto QA.
- Redacta Authorization, cookies, refresh/access tokens, contraseñas y enlaces de
  recuperación en trazas. No captures tokens en evidencias, issues o PR.
- Toda rotación o cambio de issuer/audience/algoritmo/TTL es un cambio productivo
  separado, con impacto, reversión, QA y autorización expresa.

## 12. Validación en CT637

Aplica la [regla 13](../../.clinerules/13-ct637-qa-acceptance.md), el
[runbook compartido](CT637-SHARED-QA.md) y el lifecycle del proyecto asignado.
Reutiliza el entorno aislado existente cuando sea compatible; una instancia nueva
requiere el procedimiento aditivo y autorización. No uses CT639, sus claves, su
base ni cuentas productivas para QA ordinaria.

Procedimiento mínimo:

1. Registra issue/PR, SHA/digest del candidato, proyecto Compose y criterios;
   comprueba capacidad, concurrencia, aislamiento y estado de otros consumidores.
2. Despliega solo mediante el lifecycle autorizado del proyecto. Provisiona
   identidades `@example.test` u otro dominio sintético aprobado con secretos
   independientes y permisos mínimos.
3. Ejecuta la matriz aplicable: login correcto/incorrecto, registro no público,
   continuidad de UUID, algoritmo/issuer/audience/claims, expiración, refresh y
   sustitución del refresh rotado, logout y rechazo del refresh revocado.
4. Prueba recuperación completa exclusivamente con Mailpit: correo recibido,
   `verify`, redirect permitido, cambio de contraseña, contraseña anterior
   rechazada y nuevo login. Comprueba que un redirect externo se deniega.
5. En la API candidata valida 200/401/403, roles viewer/editor cuando existan,
   propiedad, aislamiento entre tenants y denegación por defecto. Verifica que un
   token válido de otra aplicación no obtiene permisos automáticamente.
6. Registra resultados y limitaciones sin tokens ni datos sensibles; limpia solo
   fixtures propias y confirma que los demás proyectos siguen operativos.

No declares PASS por contenedores activos. El runbook CT637 conserva una incidencia
observada el 04/12/2026 en `runtime/lifecycle.sh check`; hasta verificar su
resultado actual no se puede presentar ese check como aceptación. Un despliegue o
una prueba en CT637 tampoco autoriza producción.

## 13. Monitorización y diagnóstico

CT610 monitoriza Node Exporter `192.168.1.75:9100`, cAdvisor
`192.168.1.75:8085` y el textfile de la sonda privada. Las reglas versionadas en
[`infra-auth-cutover.yml`](../../services/infra-prom/config/rules/infra-auth-cutover.yml)
usan:

- `infra_auth_synthetic_login_success`: login privado sintético correcto;
- `infra_auth_health_up`: salud privada de GoTrue;
- `node_textfile_mtime_seconds` para detectar una sonda ausente o antigua.

`InfraAuthCutoverProbeMissing` alerta si falta la métrica o supera 120 segundos;
`InfraAuthCutoverProbeFailed` alerta si login o health son cero. Ambas esperan tres
minutos. Grafana Fleet/Details complementan, pero no sustituyen la sonda funcional.

Diagnóstico de solo lectura, sin imprimir credenciales ni tokens:

| Síntoma | Comprobaciones dirigidas |
|---|---|
| Login público falla | TLS y Host de CT109, ruta/método exacto, respuesta 401/403/429, upstream privado CT639:18090 y sonda. |
| Refresh/logout falla | Query `grant_type=refresh_token`, sesión no revocada, uso del último refresh, respuesta de `/logout`; nunca reutilizar un token rotado indefinidamente. |
| API rechaza JWT | Reloj/`exp`, HS256, issuer y audience exactos, `sub` UUID y `role`; diferenciar autenticación 401 de autorización 403. |
| Recuperación no llega | `/recover` y `/verify`, redirect exacto, conectividad y autenticación STARTTLS con CT632; conservar la limitación SMTP externa NOT VERIFIED. |
| Sonda en alerta | Frescura del textfile, salud privada, red Docker, PostgreSQL y última evidencia válida; no reiniciar servicios como diagnóstico. |

No uses `/health` público, endpoints `/admin` públicos, SQL directo ni reinicios
manuales para resolver incidencias. Las correcciones persistentes se proponen en
IaC/scripts versionados con plan, reversión y autorización. Consulta la evidencia
de [corte](../roadmap/planes/INFRA-AUTH-188-EXECUTION.md) y
[retirada](../roadmap/planes/INFRA-AUTH-189-RETIREMENT.md) sin repetir sus pasos
históricos fuera de una ventana aprobada.

## 14. Consumidores y excepciones aprobadas

| Consumidor | Integración vigente |
|---|---|
| CRM UI | `supabase-js`, login/refresh/logout, recuperación y cambio de contraseña en el origen oficial |
| CRMAPI | Validación HS256 server-side, UUID, grants y autorización de negocio |
| EVA UI/API | Proxy same-origin limitado a token/logout; `/user` server-side y allowlist de UUID |
| Outline en CT633 | **Excepción existente:** conserva Dex/OIDC, issuer y JWKS; no es consumidor de GoTrue |

No se migra Outline ni se reemplaza Dex. Los mecanismos nativos preexistentes de
aplicaciones no se convierten en patrón para desarrollos nuevos: su compatibilidad
y eventual migración requieren evaluación y aprobación explícitas. Esta regla no
implanta SSO, federación ni confianza automática entre aplicaciones.

## 15. Checklist de onboarding de una aplicación

### Diseño y contrato

- [ ] Leídas las reglas 13/14, este runbook y la configuración productiva vigente.
- [ ] Justificada la necesidad de autenticación y descartada una solución paralela.
- [ ] Documentados endpoint, cliente soportado, origen HTTPS, rutas y redirects.
- [ ] Definidos UUID autoritativo, perfil local, membresía, roles, permisos y tenants.
- [ ] Definido patrón backend: JWT local con custodia del secreto o `/user` con
      timeout/fail-closed; nunca decodificación sin verificar.

### Seguridad y configuración

- [ ] Frontend contiene solo URL y clave `anon`; cero secretos o `service_role`.
- [ ] Login, refresh, logout/revocación y recuperación reutilizan `infra-auth`.
- [ ] No hay almacenamiento propio de contraseñas, JWT propios, SQL en `auth.*` ni
      rutas administrativas públicas.
- [ ] Cambios de proxy, Compose, orígenes y redirects están versionados, revisados
      y autorizados; el registro permanece cerrado salvo aprobación expresa.
- [ ] Aprovisionamiento y gestión de roles usan el mecanismo privado aprobado.
- [ ] Logs, analítica y evidencias excluyen credenciales, tokens y redirects con
      material sensible.

### Verificación y entrega

- [ ] Matriz de autenticación, recuperación, autorización, ownership y tenant PASS
      en CT637 con identidades y correo sintéticos.
- [ ] Registro público y redirects ajenos denegados; refresh rotado/revocado y
      expiración comprobados.
- [ ] Monitorización y troubleshooting del consumidor documentados sin modificar
      las alertas globales fuera de alcance.
- [ ] Revisión independiente, checks, aprobación productiva y reversión resueltos.
- [ ] Inventario/runbook del consumidor actualizados; despliegue productivo tratado
      como paso separado y evidenciado.
