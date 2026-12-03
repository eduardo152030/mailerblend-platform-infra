# CT637 · Topología de Sistenovo QA en la plataforma de conocimiento

03/12/2026 (Europe/Madrid). Fase 7. Rama `docs/ct637-knowledge-topology`,
worktree `/tmp/mailerblend-ct637-knowledge`, revisión inicial
`18a66c0d913d7d4cf01e4f5b81d1f65428bfbb77`.

El propietario creó la colección privada Sistenovo y autorizó publicar una
página con la topología de CT637, un Draw.io editable y un PlantUML, además de
la referencia a la credencial Basic Auth de QA sin publicar su valor.
La topología refleja el [inventario](../../../inventory/services/infra-sistenovo-qa.yml),
el [runtime QA](../../../services/infra-sistenovo-qa/runtime/README.md)
y la [evidencia de monitorización](CT637-MONITORING-PLAN.md).

## Resultado técnico

- CT633. [Topología definitiva CT637](https://infra-doc.mailerblend.com/doc/topologia-definitiva-ct637-infra-sistenovo-qa-O8gwVe31bd),
  colección Sistenovo, UUID `0aa6bf9f-4608-45e9-ab20-df5d4a267d57`, revisión 5.
  Verificados por API los tres enlaces a adjuntos y la referencia al runbook.
- CT634. Guardado nativo Draw.io con `files.create` HTTP 200. Al recargar y
  reabrir el editor se verificaron los nodos CT109, CT637 y Prometheus.
  [Fuente Draw.io](../../runbooks/knowledge-platform/diagrams/ct637.drawio).
- CT635. Publicación de PNG y fuente verificada por el publicador mediante
  túnel SSH estricto. Segunda publicación con la misma fuente: `unchanged`.
  [Fuente PlantUML](../../runbooks/knowledge-platform/diagrams/ct637.puml).
- Basic Auth de Chromium. La página remite a la sección «Credencial del
  runner Web por LAN» del runbook QA. No se leyó la contraseña ni se ejecutó
  un login en QA. El ingreso anterior se verificó en el
  [cierre L3 B3](CT637-L3-P-CANDIDATE.md#cierre-l3-b3-desde-lan).

Sin cambios de infraestructura ni de permisos. Siguiente paso: revisión del
propietario y uso de la referencia del runbook en la próxima sesión Chromium.

## Ronda review-02 — Propósito y alcance funcional

03/12/2026 (Europe/Madrid). Base `73468133ef47f96d19209160587afb469d138780`,
misma rama, worktree y PR #171. A petición del propietario, Outline explica
primero qué es CT637, por qué usarlo y qué comportamiento reproduce:
navegador, ingesta, CRM QA, persistencia y avisos en Mailpit. Los escenarios
incluyen regresiones de contrato, idempotencia, consentimiento y atribución
con datos sintéticos. La equivalencia se limita al recorrido funcional y
el despliegue cloud tiene su propia validación.

Revisión 9 verificada por API: se conservan los tres adjuntos y el contenido
desde «Ingreso y servicios», incluida la referencia de Basic Auth. Siguiente
paso: revisión del propietario.
