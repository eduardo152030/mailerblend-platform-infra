# Fase 7 · Ensayo sintético infra-auth (#186)

[Issue #186](https://github.com/eduardo152030/mailerblend-platform-infra/issues/186).
Rama `test/infra-auth-rehearsal-186`, worktree `/tmp/infra-auth-rehearsal-186`,
base `b544675d7a315dfc879b50b6a73786c973423d3b`. Implementación y
ejecución en runner hospedado autorizadas. [ADR-INFRA-AUTH-001](INFRA-AUTH-ADR-PROPOSAL.md).

Dos ciclos frescos con redes internas, bases separadas, GoTrue fijado y
Mailpit local. La matriz comprueba catálogo, dump/restore, GoTrue, JWT y
dependencia real de autorización CRMAPI, SMTP, independencia y dos
reversiones. Publicar métricas agregadas y resultados con limpieza
incondicional. Producción y #185 quedan fuera de esta intervención.
