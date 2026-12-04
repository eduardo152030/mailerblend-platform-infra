# Fase 7 · Retirada de GoTrue legado #189

**DONE.** Retirada verificada y custodia entregada.
[Issue #189](https://github.com/eduardo152030/mailerblend-platform-infra/issues/189) ·
[Ejecución #188](INFRA-AUTH-188-EXECUTION.md).

- Requiere #188 cerrado y aceptado, ventana aprobada y revisión independiente
  del SHA exacto de retirada.
- Verificar autoridad permanente de CT639, cero dependencias hacia el
  upstream legado, CRM/EVA operativos, regresión Outline conservada,
  telemetría y recuperación vigente aceptadas.
- Inventariar y acordar custodia de artefactos GoTrue legado, configuración,
  volumen, copias, imágenes y evidencia de reversión. Confirmar responsable
  de guardia y procedimiento de actualización y recuperación.
- Retirar solo despliegue y referencias operativas legacy aprobadas.
  Mantener PostgreSQL de negocio de CT618 y sus aplicaciones. Cualquier
  purga de datos, volúmenes o copias exige decisión expresa separada.
- La recuperación debe reconstruir los artefactos versionados aprobados
  y reconciliar mutaciones antes de devolver autoridad. Verificar plan IaC
  y salud, entregar custodia y obtener aceptación final antes de cerrar
  #189 y EPIC #183.

## Inventario vivo inicial de retirada · 4 de diciembre de 2026

El contenedor `crm-auth-auth-1` de CT618 conserva
`supabase/gotrue:v2.197.0`, detenido con `restart=no`. El marcador
operativo señala CT639. El rol `crm_auth` de CT618 carece de LOGIN y
sesiones. Siguen activos CRMAPI, UI, notificaciones y `supabase-db`
de negocio. Se conservaron el Compose legado, el esquema de origen,
la imagen y la operación inversa.

Los cinco upstreams de CT109 están en CT639 y la sonda de identidad
privada reemplazó al target legacy. Antes de retirar, comprobar
tareas externas y custodiar la salvaguarda cifrada y las referencias
de recuperación en el mecanismo existente que designe el propietario.
La copia temporal de la ventana no acredita por sí sola la retención
operativa posterior.


## Plan acotado y preflight · 4 de diciembre de 2026, Europe/Madrid

Rama `ops/infra-auth-retire-189`, worktree `/tmp/infra-auth-retire-189`,
base `b574bde642300c3a9215c043e6ca50107ab7fe9d`. #188 cerrado y aceptado.
El propietario delega custodia y guardia a Infraestructura/PVE/CRM.
El SMTP externo conserva estado NOT VERIFIED y riesgo aceptado.

La salvaguarda cifrada de la ventana #188 y su clave están resguardadas
en el almacén privado existente del operador. Se comprobó igualdad de
la huella con PVE y lectura del catálogo de pg_restore mediante descifrado
en memoria. La copia de origen se conserva. La restauración y comparación
de huellas de esa salvaguarda constan en #188. No se crea un job de
backup, sistema DR ni almacenamiento adicional.

Preflight vivo: CT639 con LOGIN, CT618 NOLOGIN y cero sesiones del rol
legado. Cada esquema conserva 27 tablas. CT618 carece de listener de
GoTrue en 18090. CT109 y el monitor de identidad apuntan a CT639.
La lista aprobada de consumidores es CRM y EVA. Las rutas administrativas
activas de este cambio requieren autoridad CT639 y se conservan los
artefactos históricos en `compose/crm-auth/recovery/`.

## Ejecución con el SHA aceptado

1. Revalidar autoridad, servicios de negocio y custodia. Transferir
   el script exacto `scripts/infra-auth/retire-189.py` a staging privado
   de CT618, verificar su huella y usar `check`. Ejecutar `retire`
   únicamente después del merge aprobado. El script serializa con la
   guarda de autoridad, retira solo el contenedor exacto detenido sin
   flags de volúmenes y mueve sus ficheros de activación a un directorio
   privado `/opt/crm-auth/recovery-189`. Preserva imagen, volúmenes,
   bases y el esquema auth con NOLOGIN. Repetir `retire` verifica
   idempotencia. No usar Compose down ni prune.
2. Actualizar el bootstrap privado en CT639 desde el SHA integrado y
   ejecutar dry-run para verificar el operador existente sin escribir.
   Mantener imagen y Compose de recuperación. Si es necesario recuperar
   el contenedor retirado, reponer la definición y crear sin arrancar.
   Devolver autoridad a CT618 exige una nueva ventana aprobada y
   reconciliación de mutaciones desde CT639, preservando un escritor.
3. Aplicar solo el binario dirigido de Notes de CT639 cuyo SHA256 es
   `63a5b854758a12cae602f2ce8d77e90f39c967ad889838a1e48f424163cc777c`.
   Plan real por TLS: una actualización de `description`, cero altas,
   bajas y reemplazos. Revalidar hash, estado y vigencia. Comparar
   descripción PVE y plan dirigido final. CT618 no es objetivo Terraform.
4. Verificar CRM UI/API, notificaciones, EVA, Outline, login/refresh,
   monitorización, autoridad y convergencia. Validación sintética de
   componentes reales en el QA existente de CT637; correo solo Mailpit.
   Registrar resultados, aceptación y cierre de #189/EPIC #183.

## Resultado de retirada · 4 de diciembre de 2026, Europe/Madrid

[PR #271](https://github.com/eduardo152030/mailerblend-platform-infra/pull/271)
integrado en `e070a79c4862a650b5362ef9d455a8bcd72d36e8` tras revisión
reforzada, CI y aprobación exacta del propietario. El plan aprobado
actualizó solo Notes de CT639. La descripción de PVE coincidió y el
plan final devolvió cero cambios.

GoTrue legado retirado. Ejecución repetida confirmó idempotencia.
Se archivaron seis ficheros de activación en el directorio privado de
recuperación de CT618. Se conservaron imagen, volúmenes y esquema
legacy con 27 tablas y NOLOGIN. CT618 mantiene CRM UI, CRMAPI,
notificaciones y Supabase PostgreSQL de negocio. El bootstrap privado
de CT639 verificó el operador migrado en dry-run, con cero altas, bajas
o cambios de rol. La release versionada conserva la guarda CT639 y no
gestiona GoTrue en CT618.

Contrato público CRM UI/API, EVA, UUID, JWT, refresh, revocación y
logout PASS. Outline conservó su cliente, issuer y JWKS de Dex.
CT639 sonda privada y exporters UP sin alertas FIRING de CT639;
Grafana Fleet y Details PASS. En CT637 pasó la prueba con su cuenta
sintética existente: login, acceso 200/401, refresh y revocación.
Mailpit healthy. El relay CT632 verificó STARTTLS, autenticación y
remitente con RSET antes de destinatario. SMTP externo NOT VERIFIED,
riesgo aceptado.

La salvaguarda cifrada y su clave se preservan en el almacenamiento
privado existente del operador; checksum y catálogo de restauración
verificados. PVE/CRM e Infraestructura reciben la guardia y custodia.
Resultado técnico PASS y aceptación condicionada del propietario
satisfecha. El cierre se registra en #189 y EPIC #183.
