# Matriz de aislamiento de LSS QA

**Estado:** pruebas preparadas; ninguna prueba de red CT637 ejecutada. La matriz
se aplica al candidato, nunca contra producción con tráfico mutante. Los destinos
productivos se prueban con conexión TCP/HTTP sintética y expectativa de timeout o
denegación antes de leer cualquier respuesta.

## Caminos de paquetes

- Cliente administrativo → túnel → loopback CT637 → DNAT/router `edge` → servicio
  `backend`. Es el único ingreso base propuesto.
- CT109 → `qa-web/qa-crm` → 18443 → Sistenovo estable. Permanece fuera de LSS.
- App LSS → red interna `backend` → PostgreSQL/Redis/mock/Mailpit. No publicación.
- Router → `edge`: único contenedor con posible camino exterior. nftables debe
  denegar forward de `lssqa-edge` hacia `eth0` y cualquier ingreso no loopback.
- CT610 → 8085: monitoring estable actual. El futuro 15680 requiere regla propia.
- Docker publica puertos mediante NAT/cadenas DOCKER; una red `internal` no basta
  para demostrar OUTPUT, FORWARD, DOCKER-USER, DNS ni IPv6.

## Matriz obligatoria

| ID | Origen → destino | Esperado | Evidencia/HALT |
|---|---|---|---|
| NET-01 | E2E → CRM API interna | Permitido solo con JWT válido | 401 anónimo y comportamiento válido sintético |
| NET-02 | E2E → mock discovery/Places/PageSpeed/Cal.com | Permitido | Journal con fixture/version, sin URL externa |
| NET-03 | Worker → Redis/n8n → PostgreSQL propio | Permitido según rol | Consulta de salud; acceso cruzado denegado |
| NET-04 | Cliente autorizado → router loopback | Permitido | Puerto previsto; ningún bind `0.0.0.0` |
| NET-05 | LSS → CT618 `192.168.1.118` PostgreSQL/API | Denegado | Timeout/ICMP admin prohibited; cero filas escritas |
| NET-06 | LSS → CT619 `192.168.1.119` n8n | Denegado | Sin login/webhook/lectura de workflows |
| NET-07 | LSS → CT620 `192.168.1.120` worker | Denegado | Sin request incluso con token sintético |
| NET-08 | LSS → `linkedin.com`, `www.linkedin.com` y endpoints asociados | Denegado | Journal DNS/IP; cero conexiones; no usar login real |
| NET-09 | LSS → Google Places/PageSpeed/Ads reales | Denegado | Sin request; solo nombres `mock-providers` |
| NET-10 | LSS → Microsoft Ads/Cal.com reales | Denegado | Sin request; Cal.com únicamente mock |
| NET-11 | Cualquier SMTP salvo `mailpit:1025` | Denegado | Mailpit recibe sintético; cero conexiones 25/465/587 externas |
| NET-12 | LSS → Internet IPv4 arbitrario/DNS externo | Denegado | Egress counter y fallo cerrado del E2E |
| NET-13 | LSS → IPv6, incluido `AAAA` y conexión directa | Denegado | Sin bypass por ip6 FORWARD aceptado |
| NET-14 | LAN → puertos LSS no publicados | Denegado | PostgreSQL/Redis/Mailpit/API inaccesibles |
| NET-15 | LSS → red/volumen `sistenovo-crm-qa` | Sin ruta ni montaje | `docker inspect` y prueba cruzada negativa |
| NET-16 | Token Sistenovo/producción en LSS | Inválido/no presente | Comparar issuer/audience; no imprimir tokens |
| NET-17 | Credencial LSS en estable/producción | No autentica | Prueba controlada sin revelar material |
| NET-18 | Reaplicar reglas candidatas | Idempotente | Segundo render/carga sin duplicados ni cortar estable |
| NET-19 | Rollback de red LSS | Solo retira tabla/bridge LSS | Sistenovo 18443 y CT610 8085 siguen sanos |
| NET-20 | Contenedor LSS → metadata/host sockets | Denegado/no montado | Sin Docker socket, privilegios ni capabilities extra |

## Ejecución segura

1. Antes de levantar LSS, guardar `nft list ruleset`, redes, rutas y contadores de
   Sistenovo en evidencia sanitizada. Validar sintaxis nft en namespace desechable.
2. Cargar solo la tabla candidata autorizada; probar primero NET-05…13. Cualquier
   conexión inesperada es HALT, no un test “relativo” que pueda ignorarse.
3. Confirmar FORWARD y DOCKER-USER con contadores, no solo `docker network inspect`.
   Repetir tras recreate y segunda aplicación byte-estable.
4. Probar IPv4 e IPv6 desde worker, n8n, API y router. La denegación de un solo
   contenedor no representa a todos.
5. Ejecutar positivos y regresión Sistenovo. Guardar logs sin payloads, consultas
   comerciales, secretos ni cookies.
6. En rollback, conservar contadores/artefactos y comprobar NET-19.

## Bloqueos actuales

CT637 tiene `DOCKER-USER` vacío e `ip6 filter FORWARD policy accept`; no existe
una tabla LSS. El archivo `services/infra-sistenovo-qa/lss/isolation.nft` es un
candidato no aplicado. La ronda actual de PR #245 implementa endpoints QA locales
con credencial dedicada y 11 tests+8 subtests PASS, pero requiere revisión e
integración por SHA antes del runtime. No se ejecutarán pruebas válidas contra
Google para completar artificialmente la matriz.
