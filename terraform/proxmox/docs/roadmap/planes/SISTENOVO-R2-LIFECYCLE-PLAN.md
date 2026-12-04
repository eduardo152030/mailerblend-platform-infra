# Sistenovo R2-D · Ciclo de vida QA

La topología CT103/AWS QA descrita aquí es evidencia histórica de R2. Para
Attribution V1, CT637 es el entorno integrado oficial según el
[plan vigente](SISTENOVO-ATTRIBUTION-PLAN.md#qa-oficial-y-niveles-de-evidencia)
y el [PR #130 integrado](https://github.com/eduardo152030/mailerblend-platform-infra/pull/130).

30/11/2026 Europe/Madrid. [Issue R2 #109](https://github.com/eduardo152030/mailerblend-platform-infra/issues/109).
La automatización depende del Compose R2-B. Operar en CT103 solo después
de verificar capacidad, revisar los cambios IaC y autorizar el destino QA.

En el host QA, elegir un directorio de estado privado fuera del repositorio.

- `python3 scripts/sistenovo-qa.py init --state /ruta/privada/qa.env --origin https://qa-crm.example.com`
  genera contraseñas y claves sintéticas sin imprimirlas. Guardar el secreto
  de ingesta en Secrets Manager QA por el canal autorizado.
- `up --state …` valida y arranca Compose. Las migraciones del repo se
  aplican sobre el volumen inicialmente vacío.
- `users --state …` crea o actualiza las dos cuentas sintéticas de GoTrue.
  El operador solo tiene lectura de form_entries y el admin puede
  recorrer otros espacios. Entregar contraseñas por el canal de secretos.
- `check --state …` verifica CRMAPI y GoTrue. Para aceptación completa,
  usar la matriz del plan R2 desde la preview TLS, con UUID por caso y
  verificación SQL y CRM. Exportar salud con `evidence --state … --output evidencia.json`
  y guardar por separado capturas, respuestas y consultas del UUID sintético.
- `stop --state …` detiene el proyecto conservando volúmenes. `down --state …`
  retira contenedores y redes, conservando la base sintética.
- `reset --state … --confirm-reset sistenovo-crm-qa` elimina el volumen
  sintético de ese proyecto y reaplica la inicialización. Exportar
  evidencia antes y volver a ejecutar `users`.
- Para la retirada definitiva, retirar primero la ruta TLS y el Gateway QA
  mediante los workflows de IaC, archivar evidencia y aplicar la retención QA
  a la base y a Secrets Manager. No extrapolar el procedimiento a CT618/9618.

La evidencia de salud no cuenta como E2E. La ruta de navegador, el export
de evidencia por caso y el control de egress requieren la infraestructura
QA completa.
