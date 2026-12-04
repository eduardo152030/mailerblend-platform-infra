# LSS Wave 2 — cualificación y preparación de QA en CT637

## Ronda `execution-01` — Profile B autorizado

- Rama/worktree: `ops/ct637-profile-b-activation`, `/home/jainer/work/mailerblend-platform-infra-ct637-activation`; base `1edb747d646493c6e66481a5c05e61c5dfd42a6b` incluye #259/#260.
- Gate B PASS: backup íntegro, off-host GPG verificado, restore 8s/60 tests y baseline sintético 6/6. No producción.
- State autoritativo único, referenciado sin copia: `/home/jainer/work/mailerblend-platform-infra-ct637-profile-b/terraform/proxmox/terraform.tfstate`. Plan obligatorio `-refresh=false`, 0 add/1 in-place/0 destroy, solo CPU/RAM/swap. Disco separado 15→30 GiB con receta #259, nunca shrink.
- Revalidar host/QA/tasks/PID/containers antes y después; baseline repetido tras recursos y tras disco. LSS solo después de aislamiento.
- Estado: plan alternativo interrumpido dejó archivo vacío; se restauró atómicamente desde copia preservada lineage `cd02930a-27db-2a1c-0843-b7caa4a20f7a` serial 325 y se adoptó backend local `path` soportado. Sin import ni apply desde estado vacío.
- Apply Profile B: 0/1/0, 26s, CPU4/RAM6144/swap2048. Proxmox reinició CT637 (PID cambió); 10 contenedores stable se arrancaron con el mismo Compose `start`, sin build/pull/recreate. 11/11 y baseline 6/6 posterior PASS. Esto queda como interrupción observada; disco aún separado.
- Receta disco: comparación histórica limitada a IDs/imágenes; StartedAt solo antes/después del resize para admitir el restart ya evidenciado sin aceptar recreación.
- Disco ejecutado: LV/ext4 15→30 GiB exactos, UUID/PID/11 IDs sin cambio; baseline posterior 6/6 y plan `-refresh=false` **No changes**. Recursos finales 4/6144/2048/30 GiB.
- LSS activation BLOCKED antes de workloads: run 47184248824 publica evidencia/SBOM, no OCI payloads. Builds exactos CT637 no igualan config CI; con buildx CI v0.39.1 y builder docker-container aislado, último config `a72baaca6fe4ee222f5dd103bb3ec6b9994808b6b6b4160d936630d92dca6412` vs esperado `f4988914801f331ae34b20041ccb4f9f815ac2a6eed3d58eac040c2e227fbc66`. No se relaja verificación. Builder temporal retirado; artefactos fallidos conservados; cero LSS services. Se requiere distribución OCI verificada o runtime CI-equivalente revisado.

## Ronda `review-04` — filesystem growth verification

- Rama/worktree: `fix/ct637-filesystem-growth`, `/home/jainer/work/mailerblend-platform-infra-ct637-fs-growth`; base `e8b2f7088598fccf5cc1824d2c4700a5051eead3`.
- Evidencia real: ext4, UUID `563025ee-e8d3-47e9-999c-e69aebc1b82d`, 3.932.160 bloques×4096=15 GiB, feature `resize_inode`; LV y FS coinciden antes del cambio.
- Alcance: exigir igualdad LV/FS antes y después, UUID estable y 30 GiB tras crecimiento; fallo parcial preserva LV y nunca shrink. Tests focused y PR propio. Revisión independiente separada antes de merge; no resize en esta ronda.

## Ronda `review-03` — state reconciliation y Profile B

- Issues #191/#240; rama `fix/ct637-profile-b-state`; worktree `/home/jainer/work/mailerblend-platform-infra-ct637-profile-b`.
- Base/inicio: `9e587283b23dc1d658cf0988240abe87ac222ba4`.
- Alcance: usar el state local autoritativo existente (lineage `cd02930a-27db-2a1c-0843-b7caa4a20f7a`, serial 321), preservar tags observados y mantener crecimiento de disco en una receta online guardada separada. Sin import/apply ni state paralelo.
- Resultado: `terraform validate`, 16 QA tests y 3 guard tests PASS. Plan `0 add/1 change/0 destroy`, CPU/RAM/swap update in-place, tags sin drift. Hash `7b65323d2b95a7e6374d479c7ade91314a20decde00e8fd6d29a6aaf18f540da`. Disco sigue ignorado por Terraform; receta dry-run por defecto, no ejecutada.
- Corrección de evidencia: los dos planes persistieron refresh/check metadata y avanzaron serial 321→325 sin cambiar recursos CT637 ni aplicar infraestructura. No se revierte state manualmente. Futuros planes usan `-refresh=false`; cualquier nueva lectura de drift requiere procedimiento separado.
- Aceptación: default sin cambios de comportamiento; plan CT637 `0 add/1 change/0 destroy`, update in-place, sin tag drift y con disco 15→30 GiB. Segunda validación/idempotencia y ventana PO siguen obligatorias.
- Implementación en esta sesión; cualquier PR resultante requiere revisión independiente separada antes de integrar.

- **Versión:** V1 propuesta, 03/12/2026 (Europe/Madrid).
- **Estado:** preparación publicada para revisión independiente; no despliegue.
- **Issues:** #240 (principal), #192; relación con #193, #194, #232 y #235.
- **Rama:** `feat/lss-wave2-ct637-qa`.
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-lss-wave2-qa`.
- **SHA de inicio:** `d04a98b3304b53396c7d0416f9458f921d12565b`.
- **Base sincronizada antes del commit:** `d9d5cf739b007c989cd090fc159ad36002756830`;
  las entradas concurrentes de ROADMAP/CURRENT-STATUS se conservaron.
- **PR:** [#252](https://github.com/eduardo152030/mailerblend-platform-infra/pull/252), abierto y no fusionado.
- **Ronda/artefacto:** `implementation`, `reasoning-content/Diff/12-03-2026_15-47-39_diff_lss-wave2-ct637-qa_implementation.diff`.

## Alcance

Inventario sanitizado de solo lectura de CT637, medición de capacidad, diseño de
reutilización y aislamiento, definiciones candidatas para LSS, mocks sintéticos,
provenance de artefactos, observabilidad propuesta y runbooks de despliegue,
rollback y aceptación de #244/#245. Se conservan intactos el proyecto
`sistenovo-crm-qa`, su base `sistenovo_qa`, su volumen, red, API/UI, CT109,
CT610, producción y las ramas/worktrees de Wave 1.

No se autoriza ni se ejecuta `terraform apply`, resize, alta de otro LXC,
cambio de firewall o Prometheus en vivo, migración, reinicio, despliegue,
activación de workflows, actividad LinkedIn ni merge.

## Ronda `review-02` — consolidación y preservación

- Inicio: `09e6cef170ed09e76d2e9a20b26b635f57a00f6b`; base main `d9d5cf739b007c989cd090fc159ad36002756830`.
- Implementación/remediación: sesión Cline actual; no revisión independiente.
- Añadidos: manifiesto sanitizado de preservación, capacidad PVE, Profile B IaC, evidencia de plan, lifecycle guardado/lock, mocks compatibles #245, backup/restore, baseline Sistenovo, matriz de dependencias y handoffs.
- Plan real: `1 add/0 change/0 destroy` por ausencia de state file; **Gate C BLOCKED**, no apply/import. Se exige adopción revisada y plan `0 add/1 change/0 destroy`.
- Validación local: 16 tests PASS, compile/syntax/JSON/YAML/diff/secret checks. Docker/firewall CT637, backup/restore y regresión funcional viva no ejecutados.
- Dependencias nuevas: #253 para #246; PR parcial de #192 depende de esta rama. Los HEAD finales se registran en cada PR; todo cambio posterior invalida evidencia.

## Criterios de aceptación de esta preparación

- [x] Comparar inventario Git y estado observado con fecha y evidencia sanitizada.
- [x] Medir recursos actuales y la historia disponible sin extrapolarla a 7 días.
- [x] Separar Sistenovo integrado, candidatos LSS y ensayos destructivos.
- [x] Definir perfiles A/B/C y una recomendación mínima sin aplicar cambios.
- [x] Preparar Compose sin `latest`, sin volumen `sistenovo_qa` y sin worker de
  navegador/automatización LinkedIn.
- [x] Preparar mocks locales, smoke E2E y matriz de aislamiento positiva/negativa.
- [x] Ejecutar 11 pruebas estáticas/unitarias, `py_compile`, `sh -n` y `git diff --check`.
- [x] Publicar PR no fusionado; la evidencia de cierre se añade a #192/#240 sin cerrarlos.
- [ ] Obtener revisión independiente; la preparación no equivale a cualificación.

## Criterios que siguen abiertos para #240

- Construcciones limpias repetibles y mapa fuente→digest para todos los artefactos.
- Endpoint injection del Signals Worker: #245 conserva URLs Google absolutas.
- Backup verificado antes del despliegue, restauración aislada y RPO/RTO de QA.
- Firewall/DOCKER-USER efectivo, IPv4/IPv6, DNS, Mailpit y denegaciones reales.
- Capacidad bajo carga con perfiles on-demand y Profile B aprobado si se confirma.
- Matriz Wave 1 y regresiones Sistenovo ejecutadas sobre SHA/entorno exactos.
- Revisión independiente y aceptación PO antes de cualquier despliegue.

## Pruebas requeridas de la ronda local

1. `python3 -m unittest tests.crm.test_lss_wave2_qa -v`.
2. `python3 -m py_compile` para mock, smoke y empaquetador.
3. Render/parse YAML, chequeo de referencias inmutables, redes, perfiles, límites,
   nombres de bases/volúmenes y ausencia de destinos productivos/LinkedIn.
4. `git diff --check` y diff diferencial desde la base inicial.

No hay daemon Docker local: la validación de engine Compose, imágenes y red se
declara pendiente; un parse YAML no se reporta como ejecución de contenedores.

## Secuencia futura, sujeta a autorización

1. Resolver artefactos #192 y la inyección de providers sin alterar Wave 1 aquí.
2. Aprobar Profile B y una ventana; capturar backup y manifiesto previos.
3. Aplicar solo recursos/red aprobados con plan y rollback independientes.
4. Instalar artefactos inmutables en proyectos nuevos, sin ingress público.
5. Ejecutar aislamiento negativo antes de CRM/worker; HALT ante cualquier fuga.
6. Ejecutar aceptación Wave 1, regresiones Sistenovo, E2E, observabilidad y restore.
7. Conservar o retirar solo recursos LSS según runbook; nunca resetear Sistenovo.

## Evidencia y desviaciones

Inventario y capacidad se documentan en `CT637-QA-QUALIFICATION.md` y
`CT637-CAPACITY-ASSESSMENT.md`. La historia Prometheus disponible fue de 48
puntos horarios, no siete días. Los backups encontrados son manuales y locales;
no prueban schedule, retención ni RPO/RTO. La recomendación condicionada no es
una aceptación de QA ni autorización operativa.
