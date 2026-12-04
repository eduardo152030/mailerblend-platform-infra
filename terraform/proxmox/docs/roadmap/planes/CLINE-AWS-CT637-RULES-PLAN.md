# Reglas permanentes para AWS y aceptación en CT637

02/12/2026 (Europe/Madrid). Fase 7. Versión 1.
Estado: DONE documental; PR #164 abierto para revisión.

- Rama: `docs/aws-ct637-agent-rules`.
- Worktree: `../mailerblend-platform-infra-aws-ct637-rules`.
- Base y SHA inicial: `047b852e50fbe65a7d1fca6999f48bbf201278ab` (`origin/main`).
- Ronda: `implementation`.

## Alcance

Crear la regla 12 para exigir autorización expresa antes de cualquier cambio
en AWS y la regla 13 para establecer CT637 como entorno oficial de aceptación.
Añadir ambas referencias a `AGENTS.md` y registrar el cambio documental en el
roadmap y el estado actual.

Quedan excluidos los cambios de infraestructura, las operaciones en AWS, las
modificaciones de CT637 y la ejecución de pruebas que alteren sus datos. La
aprobación de este plan no autoriza ninguna de esas acciones.

## Ampliación `review-01`

02/12/2026 (Europe/Madrid). A petición del propietario, incorporar al último
commit la actualización de `terraform/proxmox/.clineignore` preparada en el
checkout principal. Base de la ronda: `14d5f2a65bae6fee8681cb2e009ac6933c236cde`.
Copiar el archivo sin modificar su origen y conservar el diff anterior.


## Criterios de aceptación

- La regla 12 contiene la prohibición para todas las vías indicadas, las
  lecturas permitidas, la puerta «autorizo» y el alcance limitado de cada
  autorización.
- La regla 13 contiene el uso obligatorio de CT637 para aceptación con
  componentes reales, sus excepciones, el uso exclusivo de Mailpit y la
  protección de la configuración y los datos.
- `AGENTS.md` enlaza ambas reglas.
- Todos los enlaces locales añadidos resuelven a archivos existentes.
- El diff contiene únicamente documentación de esta tarea.

## Pruebas requeridas

- `git diff --check`.
- Comprobación de existencia de los enlaces locales añadidos.
- Búsqueda de los requisitos obligatorios en ambas reglas.
- Revisión del diff completo y del artefacto diferencial de la ronda.

Al tratarse exclusivamente de documentación, no se requiere ejecutar
aceptación en CT637 ni realizar operaciones en AWS.

## Resultado y publicación

02/12/2026 (Europe/Madrid). Implementación documental completada:

- `git diff --check` y `git diff --cached --check`: PASS.
- Contenido obligatorio de las reglas 12 y 13 y referencias de `AGENTS.md`: PASS.
- Seis destinos de enlaces locales añadidos: PASS.
- Diff inicial limitado a seis archivos documentales, sin secretos ni cambios ajenos.
- Sin operaciones AWS, cambios en CT637 ni pruebas de aceptación.

[PR #164](https://github.com/eduardo152030/mailerblend-platform-infra/pull/164)
abierto para revisión; aprobación e integración pendientes del propietario.

### Resultado `review-01`

`.clineignore` copiado byte a byte desde el checkout principal, conservando el
origen. `git diff --check`: PASS. La ronda contiene únicamente ese archivo y
la trazabilidad de este plan, incorporados al último commit por petición del
propietario.
