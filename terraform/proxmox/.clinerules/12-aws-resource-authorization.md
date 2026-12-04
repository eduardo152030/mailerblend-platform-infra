# 12 — Autorización expresa para recursos de AWS

## Regla principal

Está terminantemente prohibido crear, modificar o destruir recursos en AWS
sin la autorización expresa del propietario en el chat.

La prohibición afecta a cualquier vía, incluidos:

- `terraform apply` y `terraform destroy`;
- AWS CLI;
- SDKs de AWS;
- CloudFormation;
- CDK;
- scripts, programas o cualquier otra herramienta capaz de cambiar recursos
  de AWS.

## Acciones permitidas sin autorización

Se pueden ejecutar sin autorización previa:

- Lectura de código y configuración.
- `terraform plan`.
- `terraform validate`.
- `terraform fmt`.
- Comandos AWS estrictamente de solo lectura, como operaciones `describe`,
  `list` y `get`.

Que una herramienta esté permitida para lectura no autoriza a utilizarla para
crear, modificar o destruir recursos.

## Puerta obligatoria antes de cambiar AWS

Antes de cualquier acción que cree, modifique o destruya algo en AWS:

1. Explicar qué recurso se verá afectado, en qué cuenta y región, y el coste
   estimado si aplica. Si el coste no puede determinarse, indicarlo
   expresamente en lugar de inventarlo.
2. Detenerse y esperar a que el propietario responda explícitamente
   «autorizo» en el chat.

No se debe ejecutar la acción mientras no exista esa respuesta.

## Alcance de la autorización

Una autorización vale únicamente para la acción concreta descrita y
autorizada. No se extiende a acciones posteriores, otros recursos, otras
cuentas o regiones, ni a repeticiones o ampliaciones del cambio.

No se puede inferir autorización a partir de permisos concedidos para otra
tarea o para otro proveedor de infraestructura.

## Ante la duda

Si existe cualquier duda sobre si una acción puede crear, modificar o
destruir recursos en AWS, la acción se considera prohibida: no se ejecuta y
se pregunta primero al propietario.
