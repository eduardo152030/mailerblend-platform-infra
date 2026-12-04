# LSS · Transporte cifrado hacia CT630

4 de diciembre de 2026 (Europe/Madrid). Fase 7 · Wave 4. Base de ronda
`4ab19bfeefb89499c0e734747d6501bef64db5a8`. Rama
`feat/lss-local-ai-transport`; worktree
`/tmp/mailerblend-platform-infra-lss-local-ai`. Seguimiento #218/#219 y [PR #298](https://github.com/eduardo152030/mailerblend-platform-infra/pull/298).
El propietario seleccionó `gemma-4-26b`. Consultar [paridad y
activación](LSS-PRODUCTION-QA-PARITY-PLAN.md) para el baseline.

## Alcance

Añadir inferencia real al workflow `LssCommercialQa1`, preservando el
workflow anterior y la credencial del worker. La ruta sigue en backend
LSS aislado. Usa el router actual con un socket Unix que entrega una
conexión SSH autenticada a CT630. El destino autorizado de inferencia
es únicamente POST `/v1/chat/completions` del llama.cpp existente en
CT630. No cambia CT639 ni el aislamiento de credenciales humanas.
La respuesta solo admite referencias verificadas y una hipótesis de
vocabulario limitado. El pack y borrador quedan pendientes.

El [contrato operativo](../../../services/infra-sistenovo-qa/lss/inference/transport/README.md)
documenta las unidades, la clave restringida, el token QA, la aceptación
y la reversión. El cambio añade una entrada dedicada de clave
privilegiada con comando forzado en CT630, por lo que su activación
requiere revisión reforzada y autorización específica. El servicio
SSH existente se conserva. No se cargan modelos de forma automática
desde n8n. La guarda de PVE sigue aplicando al calentamiento coordinado.

## Avances y evidencias

- #297 integrado en main con revisión independiente del SHA
  `97661d5d16a533c6b2be124d3a626820aa38fd9b` y los tres checks
  aprobados. Merge `b086087d1307e2e80feb99af2fcd2ec548aa94ac`.
- [n8n QA](https://qa-n8n.mailerblend.com/n8n/):
  `lss-n8n-owner@example.test`, referencia CT637
  `/opt/lss-qa/n8n-owner-identity.json`.
- [CRM LSS QA](https://qa-lss.mailerblend.com/linkedin-sourcing):
  `lss-review@example.test`, referencia CT637
  `/opt/lss-qa/lss-review-identity.json`. Ambas referencias verificadas
  root 0600. Recuperación por operador autorizado mediante transferencia
  protegida directa al gestor aprobado, sin imprimir el contenido.
- n8n HTTPS autenticado y ejecución manual 3 previa. Verificados en
  desarrollo casos negativos de ruta, token, codificación, referencia
  de evidencia, modelo frío y salida con draft indebido. Se validó en
  JavaScript local el resultado y el rechazo de procedencia incorrecta.
  El transporte y workflow extendido están en implementación local,
  pendientes de revisión y activación en QA. Systemd, Compose y Nginx
  pasaron validación de sintaxis en CT637 con archivos temporales.
- La revisión pidió cerrar la carrera de carga de modelos, fijar los
  valores y el hash de la fixture y explicitar el cierre de conexiones
  al revertir. El relay usa `autoload=false` y requiere una ventana
  root de 15 minutos tras el calentamiento con guarda. La prueba
  negativa del binario CT630 `b1b770d` devolvió HTTP 400 para Gemma
  descargado y confirmó que siguió descargado. Los valores canónicos
  de Places y el hash quedan fijados y se rechazan discrepancias.
  La fase de reversión identifica los responsables y el drenaje.
- CRM desplegado sigue en `9a803d57`, autenticación GoTrue y Leads 200,
  Dashboard y KB 500. [Dependencia comunicada a Kimi](https://github.com/eduardo152030/mailerblend-platform-infra/pull/289#issuecomment-7419380489).
  El contrato de #289 y migración 30 siguen sin desplegar. Pendientes
  nodo de persistencia, ID de lead y replay. No hay integración CRM
  aceptada.

Siguiente paso: revisión del SHA y activación acotada del transporte,
luego ejecución autenticada de inferencia, y conexión del import cuando
Kimi acredite su runtime.
