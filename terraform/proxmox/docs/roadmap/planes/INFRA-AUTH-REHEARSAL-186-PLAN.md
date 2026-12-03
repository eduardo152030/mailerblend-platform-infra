# Fase 7 · Ensayo sintético infra-auth (#186)

[PR #247](https://github.com/eduardo152030/mailerblend-platform-infra/pull/247) · [Issue #186](https://github.com/eduardo152030/mailerblend-platform-infra/issues/186).
Rama `test/infra-auth-rehearsal-186`, worktree `/tmp/infra-auth-rehearsal-186`,
base `b544675d7a315dfc879b50b6a73786c973423d3b`. Implementación y
ejecución en runner hospedado autorizadas. [ADR-INFRA-AUTH-001](INFRA-AUTH-ADR-PROPOSAL.md).

Dos ciclos frescos con redes internas, bases separadas, GoTrue fijado y
Mailpit local. La matriz comprueba catálogo, dump/restore, GoTrue, JWT y
dependencia real de autorización CRMAPI, SMTP, independencia y dos
reversiones. Publicar métricas agregadas y resultados con limpieza
incondicional. Producción y #185 quedan fuera de esta intervención.

## Reproducción y custodia

Ejecutar el workflow `infra-auth synthetic rehearsal` en el PR. Una vez
habilitado en main también admite dispatch. Dos jobs independientes
instalan las dependencias de CRMAPI con Python 3.12 y ejecutan
`migration.py <ruta-informe.json>` junto al Compose de ensayo usando
`PYTHONPATH=../../../api`. Usar únicamente Docker Linux desechable y
sin acceso a producción. Cada ciclo crea redes internas independientes
para origen, destino y negocio. El runner accede al puente de cada
proyecto sin publicar puertos. El OTP sintético dura 20 s para comprobar
expiración real. GoTrue conserva el issuer sintético
entre origen y destino, y usa Mailpit en su propia red.

El dump lógico de `auth` corre con el cliente interno PG16. El rol
`crm_auth` se recrea mediante el init versionado. El archivo temporal
está cifrado y su integridad se comprueba antes de restaurar. El
descifrado y las comparaciones de datos se mantienen en memoria. Tras
congelar GoTrue se transfieren el estado completo y las secuencias.
La reversión con escrituras restaura el estado del destino en el origen
antes de habilitar su GoTrue. El informe subido conserva resultados y
métricas, sin copias, credenciales ni filas. Python elimina los
temporales y verifica el borrado de recursos. El job tiene un paso de
limpieza de respaldo que solo selecciona sus proyectos por etiqueta.

## Interpretación de evidencia

El router real `GET /v1/gastos/{gasto_id}` consulta PostgreSQL de negocio
con un rol lector sintético. Se conserva la asociación fixture–UUID
al cambiar el proveedor, se comparan los resultados 401/403/200 y
no se conectan almacenes reales. Los tiempos se miden en GitHub Actions.
El corte mide desde el arranque del destino hasta la validación del token.
La reversión mide desde la congelación hasta validar las mutaciones
reconocidas, y excluye DNS/proxy reales. El ensayo lógico no mide el
RPO de incidentes con pérdida de almacenamiento ni sustituye un ensayo
de backup base y WAL. Los límites de CPU/memoria son del par GoTrue/PG
y el host ejecuta servicios adicionales. No se asigna capacidad PVE
con estos datos.

## Evidencia de ejecución

[Run de cobertura reforzada](https://github.com/eduardo152030/mailerblend-platform-infra/actions/runs/47121548346):
dos ciclos limpios con 33 comprobaciones PASS por ciclo y limpieza
verificada. Corrigió el fallo previo de compilación de asyncpg bajo
Python 3.14 al adoptar Python 3.12, alineado con CRMAPI. El estado final
se publica en #186 y en los artefactos redactados de Actions.
