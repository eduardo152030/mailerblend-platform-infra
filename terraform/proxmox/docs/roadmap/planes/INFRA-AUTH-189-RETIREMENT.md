# Fase 7 · Preparación de retirada de GoTrue legado #189

**Propuesta pendiente de autorización específica.**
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
