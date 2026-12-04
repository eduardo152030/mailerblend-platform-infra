# 13 — CT637: entorno oficial de aceptación (QA)

## Regla principal

CT637 es el entorno oficial de aceptación del homelab Proxmox. Ejecuta
componentes reales mediante Docker Compose, incluidos PostgreSQL, GoTrue,
CRMAPI y Mailpit.

Cualquier validación de aceptación que requiera componentes reales se realiza
en CT637, no en local ni mediante mocks.

## Cuándo utilizar CT637

Debe utilizarse CT637 cuando sea necesario validar contra componentes reales,
incluidos:

- Pruebas de integración o end-to-end.
- Cambios que afecten a la base de datos.
- Cambios que afecten a la autenticación mediante GoTrue.
- Cambios que afecten a CRMAPI.
- Cambios que afecten al envío o procesamiento de correo.
- La validación final de un cambio antes de darlo por terminado.

No es necesario utilizar CT637 para cambios de documentación, formato o
refactors sin cambio de comportamiento que ya superen sus tests unitarios.

Los tests unitarios y las comprobaciones locales siguen siendo útiles durante
el desarrollo, pero no sustituyen la aceptación en CT637 cuando esta sea
requerida por los criterios anteriores.

## Correo de prueba

Para verificar correos se utiliza Mailpit en CT637.

Nunca se deben enviar correos reales durante las pruebas. El correo generado
por los flujos de aceptación debe dirigirse exclusivamente a Mailpit.

## Protección del entorno

No se debe modificar la configuración de CT637, incluidos Docker Compose,
volúmenes o datos, sin la autorización expresa del propietario.

La autorización para ejecutar una prueba no implica autorización para cambiar
la configuración, reconstruir volúmenes o alterar datos fuera del
procedimiento autorizado.

## Acceso y ejecución de pruebas

Si no se sabe cómo acceder a CT637 o cómo lanzar las pruebas, buscar primero
las instrucciones existentes en `docs/`, los archivos `README.md`, el runbook
aplicable y `scripts/`.

Puntos de partida disponibles en este repositorio:

- [Runtime de Sistenovo QA](../services/infra-sistenovo-qa/runtime/README.md).
- [Ciclo de vida de QA](../services/infra-sistenovo-qa/runtime/lifecycle.sh).
- [Comprobaciones de QA](../scripts/sistenovo-qa.py).

Si después de consultar esas fuentes el acceso o el procedimiento siguen sin
estar claros, preguntar al propietario. No inventar credenciales, direcciones,
comandos, rutas ni procedimientos.
