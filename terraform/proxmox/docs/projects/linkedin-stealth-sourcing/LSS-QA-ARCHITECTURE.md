# Arquitectura propuesta de QA integrada Sistenovo + LSS

**Estado:** candidato versionado, no desplegado. Base de implementación y SHA se
registran en `docs/roadmap/planes/LSS-WAVE2-CT637-QA.md`.

## Límites de confianza

1. **`sistenovo-crm-qa` (estable).** Conserva API/UI/GoTrue, `sistenovo_qa`,
   `sistenovo-crm-qa_qa_postgres`, Mailpit, Nginx, preview, gateway, worker,
   CT109 y CT610. Solo ejecuta la versión integrada aprobada; nunca una rama PR.
2. **`lss-integrated-qa` (candidato aislado).** CRM API/UI/GoTrue candidatos,
   dos PostgreSQL, n8n, Signals Worker, Redis, Mailpit, mocks, router y result
   exporter. Proyecto, credenciales, volúmenes y red propios. Sin DNS público ni
   arranque persistente por defecto.
3. **`lss-migration-rehearsal` (desechable).** Un PostgreSQL por ejecución, red
   interna, volumen anónimo eliminable y fixtures sintéticos. Aquí se ejecutan
   migración 28, rollback y pruebas destructivas; nunca sobre las bases 1 o 2.

La reutilización de servicios estables es para regresiones de compatibilidad,
no para compartir credenciales o datos mutables. No se une el proyecto LSS a la
red Sistenovo. Compartir PostgreSQL/Mailpit habría exigido modificar sus redes y
ampliar el impacto; se prefieren instancias dedicadas para esta fase.

## Servicios y datos

| Servicio candidato | Base/volumen | Rol y límite |
|---|---|---|
| `crm-postgres` | `lss_crm_qa`, `lss_crm_postgres` | DDL solo durante provisión; 512 MiB |
| `crm-api` | DSN `lss_crm` | API revisada, sin DDL en ejecución; 384 MiB |
| `auth` | esquema `auth` de `lss_crm_qa` | Login `lss_auth`, JWT exclusivo; 192 MiB |
| `crm-ui` | Sin estado | Build de UI candidata, nunca la UI estable; 128 MiB |
| `n8n-postgres` | `lss_n8n_qa`, `lss_n8n_postgres` | Base exclusiva n8n; 384 MiB |
| `n8n` | `lss_n8n_home` | Workflows sanitizados e inactivos al importar; 1280 MiB |
| `signals-worker` | Sin volumen | Token propio; 256 MiB; providers deben ser inyectables |
| `redis` | Sin volumen persistente | Cola sintética, 96 MiB |
| `mailpit` | Sin volumen | SMTP y UI solo mediante router; 96 MiB |
| `mock-providers` | Sin estado durable | Discovery/Places/PageSpeed/Cal.com sintéticos |
| `result-exporter` | `lss_qa_results` | Métricas sanitizadas de E2E/aislamiento |
| `e2e-runner` | Perfil `e2e` | Ejecución única; 512 MiB |

Los roles `lss_crm`, `lss_auth`, `lss_n8n` y `lss_worker` tienen contraseñas
sintéticas diferentes y privilegios mínimos. Los secretos de administrador solo
se usan en inicialización desechable y no se entregan a aplicaciones. El JWT
issuer es `https://lss-crm.qa.test/auth/v1`, audience `authenticated`; n8n usa
otra encryption key. Ningún secreto procede de CT618/619/620 ni del estable.

## Red, puertos y nombres

- `backend`: `internal: true`, IPv6 off, subred 172.28.0.0/24. Toda la lógica y
  datos residen aquí; no tiene salida externa.
- `edge`: IPv6 off, bridge `lssqa-edge`; solo `router` se conecta. El archivo
  `isolation.nft` propuesto niega forward desde ese bridge, incluida producción.
- Router publica únicamente loopback: CRM `127.0.0.1:18097`, n8n
  `127.0.0.1:15679`, Mailpit `127.0.0.1:18098`. El acceso inicial es por túnel
  administrativo aprobado; CT109 no cambia.
- Los nombres `qa-lss-crm.mailerblend.com` y `qa-lss-n8n.mailerblend.com` son
  propuestos, no creados. TLS/DNS privados requieren otro cambio autorizado.
- Un overlay futuro de monitoring puede publicar `192.168.1.74:15680`, limitado
  a CT610. No se incluye en el arranque base ni se modifica Prometheus en vivo.

PostgreSQL, Redis, mocks, API y worker no publican puertos al host. No hay
`network_mode: host`, socket Docker montado, `privileged`, `latest` ni referencias
a producción en el Compose. La red interna es defensa en profundidad, no prueba
de firewall. La matriz de aislamiento exige probar el camino real de paquetes.

## Ciclo de vida

Los servicios base se construyen/cargan por digest y se inician con ingress
cerrado. `e2e-runner` se ejecuta con `--rm --profile e2e`; rehearsal usa otro
proyecto y se elimina con `--remove-orphans -v` solo después de comprobar nombre.
Los contenedores no tienen restart permanente. `stop` conserva volúmenes LSS;
`reset` es una operación separada que exige autorización y nunca acepta el
proyecto o volumen Sistenovo. Rollback retira solo contenedores/red/imágenes LSS
no usadas y conserva evidencia; no ejecuta rollback destructivo sobre la base
estable.

## Wave 1 y compatibilidad

#244 se instala solo como imagen candidata en el proyecto 2; migración 28 se
ensaya primero en 3 con fixtures legacy sintéticos. La regresión de atribución y
conversiones se repite tanto en el estable sin cambios como en el candidato con
su propia secuencia de migraciones. #245 se prueba como imagen worker candidata.
Sus URLs Google codificadas impiden redirigir valid-token a mocks: se requiere un
cambio revisado de configuración de endpoints; no se relaja el firewall ni se
usan APIs reales para eludirlo.

Aprobación genera como máximo `AWAITING_MANUAL_ACTION`. Los informes sintéticos
quedan `USER_REPORTED/UNVERIFIED`. Los mocks no implementan LinkedIn; una ruta de
prueba registra y rechaza cualquier intento para hacer visible la violación.

## Reproducibilidad y promoción

`package_artifacts.py` exige SHA de fuente de 40 hex, imagen `@sha256:` de 64 hex,
digest de definición Compose, versión de migración/workflow/fixture y checksum de
cada archivo de entrada. Produce un manifiesto sin secretos. Los Dockerfiles de
mock/E2E fijan el base por build arg digest; CRM/n8n/worker requieren sus fuentes
revisadas y pipelines de #192, todavía no cerrados. No se promociona una imagen
por tag ni por haber pasado solo parse estático.
