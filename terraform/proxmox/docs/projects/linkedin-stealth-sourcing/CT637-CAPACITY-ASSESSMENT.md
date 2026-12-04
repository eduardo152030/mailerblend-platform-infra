# CT637 — evaluación de capacidad para LSS QA

**Medición:** 03/12/2026. Las cifras son de QA inactivo/intermitente; no sustituyen
una prueba de carga. La recomendación no autoriza resize.

## Evidencia actual e histórica

| Métrica | Observación |
|---|---:|
| RAM usada instantánea | 491 MiB; 2580 MiB disponibles |
| RAM usada Prometheus | 524.230.656 bytes en la última muestra |
| RAM máxima, ventana disponible | 594.280.448 bytes (~567 MiB) |
| Swap actual/máximo | ~12 MiB / 12.951.552 bytes |
| CPU actual agregada | 0,024 cores |
| CPU máxima agregada | 0,0823 cores; 2,74% de 3 vCPU |
| Presión/OOM cgroup | `some/full=0`; `oom=0`, `oom_kill=0` |
| Kernel OOM desde 01/11 | Sin coincidencias en el barrido de solo lectura |
| Disco | 8,9 GiB libres; Docker 1,3 GiB; backups 1,3 GiB |
| PostgreSQL | 16 MB de base; volumen completo 71 MiB |

Prometheus devolvió 48 puntos horarios para memoria/swap/CPU, correspondientes a
la historia disponible desde el alta reciente de targets. No se presenta como
semana completa. Los límites de memoria de los diez servicios Sistenovo suman
1.920 MiB, pero el working set instantáneo fue aproximadamente 202 MiB. cAdvisor
usa ~58 MiB sin límite específico. La suma de límites no es consumo real.

El nodo PVE tenía ~22 GiB RAM disponible y 42 GiB libres en root en la muestra;
su swap usado era ~6,8 GiB. Esto sugiere capacidad puntual, no garantiza
admisión sostenida ni espacio para 30 copias. Antes de un resize hay que revisar
`local-lvm`, thin pool, otros CT y política de backup sin exponer estado sensible.

## Estimación incremental

| Carga incremental | RAM reservada propuesta | Disco inicial estimado |
|---|---:|---:|
| CRM PostgreSQL candidato | 512 MiB | 0,3–1 GiB con rehearsal |
| n8n PostgreSQL | 384 MiB | 0,3–1 GiB |
| n8n QA, heap máximo 1 GiB | 1.280 MiB | 0,6–1,2 GiB de imagen/datos |
| Signals Worker | 256 MiB | 0,2–0,5 GiB |
| Redis sin persistencia | 96 MiB | <0,1 GiB |
| Auth/UI/Mailpit/router/mocks | 512 MiB | 0,3–0,8 GiB |
| E2E on-demand | 512 MiB | 0,2–0,8 GiB |
| Dos builds, OCI, evidencias y backup previo | — | 3–6 GiB adicionales |

Son límites de ingeniería para impedir sobreconsumo, no consumos medidos. Los
mocks comparten imagen y el E2E no permanece activo. Los ensayos de migración
usan un PostgreSQL efímero de 384 MiB y se detienen al terminar.

## Comparación de perfiles

| Perfil | Evaluación |
|---|---|
| **A — 3 vCPU/3 GiB/1 GiB swap/15 GiB** | Suficiente para el stack actual y mocks unitarios. No deja margen seguro para n8n (heap), dos PostgreSQL, E2E y ensayo concurrente. 8,9 GiB libres quedan ajustados tras imágenes y backup; swap no debe usarse como RAM de diseño. **No recomendado para QA integrada.** |
| **B — 4 vCPU/6 GiB/2 GiB swap/30 GiB** | Mínimo recomendado. Permite límites anteriores, headroom del SO/cAdvisor y ráfagas E2E secuenciales. El disco absorbe artefactos y backups previos, no automáticamente 30 días off-host. Ejecutar ensayos/E2E por perfiles y nunca todos los ensayos a la vez. |
| **C — 6 vCPU/8 GiB/2 GiB swap/40 GiB** | Reservar para concurrencia sostenida, varios candidatos o E2E de navegador futuro (no LinkedIn). No hay evidencia que justifique este coste ahora. |

**Decisión propuesta:** Profile B, con n8n limitado a 1,25 GiB, E2E y rehearsal
on-demand, y una sola carga pesada activa. Profile A no se declara suficiente por
la ausencia de prueba de carga y por el margen de disco. Profile C queda como
escalado condicionado a saturación medida después de B.

## Capacidad PVE y plan Terraform — 03/12/2026

Lectura estricta de solo lectura: nodo `pve` con 4 cores físicos, 33.533.042.688 bytes RAM totales y 14.597.083.136 usados en la muestra; `local-lvm` 429.589.004.288 bytes totales, 296.244.577.357 usados y 133.344.426.931 disponibles. Thin pool `data` 68,96%, metadata 2,82%. Hay 31 LXC activos, 60 vCPU configurados y 119.244.062.720 bytes RAM configurada: existe sobreasignación significativa; capacidad puntual no garantiza admisión sostenida.

Profile B añade 1 vCPU, 3 GiB RAM, 1 GiB swap y 15 GiB virtuales. El espacio thin disponible es suficiente en la muestra, pero hay que revalidar memoria disponible, CPU steal/latencia, otros workloads y espacio real antes de la ventana. La imagen candidata y el workspace de backup se estiman en 3–6 GiB, no medidos por builds ausentes. E2E/rehearsal siguen serializados.

`inventory/services/infra-sistenovo-qa.yml` declara Profile B como propuesta. `terraform validate` y freshness PASS. El plan dirigido terminó 0, pero **1 add / 0 change / 0 destroy** porque no hay state file: no es apto para CT637 existente y no debe aplicarse. Hash del plan privado `d10e98bd26fba4a4d1a3f44a24c13f1fb392cc6f87d62455c044c50ea2545fef`. Detalles en `CT637-TERRAFORM-PLAN-EVIDENCE.json`.

**Reconciliación posterior:** el state autoritativo ya existía en el checkout original. Con `-state=` y preservación de tags, el plan es `0 add/1 change/0 destroy`, update in-place solo CPU/RAM/swap, hash `7b65323d2b95a7e6374d479c7ade91314a20decde00e8fd6d29a6aaf18f540da`. Disco permanece ignorado y usa `resize-profile-b.py` guardado tras Gate B/autorización. La ventana es obligatoria; no shrink ni apply actual.

## Criterios de admisión y HALT

- Mantener ≥1 GiB disponible sin contar swap durante E2E; HALT si `memory.events`
  incrementa `oom`/`oom_kill`, si hay presión full sostenida o swap creciente.
- HALT al superar 80% de CPU por 10 min en la prueba o si Sistenovo estable degrada.
- Reservar ≥8 GiB libres antes de construir/ensayar; HALT al llegar a 20% libre.
- Medir working set por contenedor, crecimiento de volúmenes y duración de E2E.
- No ejecutar build + rehearsal + E2E en paralelo. No usar `docker system prune`.
- Tras la prueba, comparar de nuevo perfiles B/C con datos reales antes de pedir C.

Los perfiles Compose de candidato separan servicios base, `e2e`, `monitoring` y
`rehearsal`; su existencia no modifica el arranque actual. Los contenedores LSS
no tienen `restart: unless-stopped`: una intervención no debe reactivarlos tras
un reinicio no planificado.
