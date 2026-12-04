# LSS Wave 1/2 — matriz consolidada de dependencias

Fecha: 03/12/2026. Ninguna fila implica merge, despliegue o aceptación PO. GitHub y los HEAD de PR son la fuente de estado; esta matriz no sustituye revisión independiente.

| Elemento | Alcance/resultado | Depende de | Estado/pendiente |
|---|---|---|---|
| PR #244 | Integridad CRM y migración 28 | #195/#196/#200/#201/#203; #253 para baseline verde | Candidato con CI previo; sincronización/revisión final y runtime QA |
| PR #245 | Worker auth/manual-only + endpoint QA | #230/#231/#235 | Endpoint mocks local PASS; Docker/Proxmox/IPv6 y revisión separada |
| PR #253 / #246 | Fixture consent v2 + negativas v1/granular | Ninguna de aplicación | 60 passed/0 skipped en integración temporal #244+#246; revisión separada |
| PR #252 / #240 | CT637 preservación, Profile B, Compose, lifecycle, isolation/runbooks | #192; #193; #194; #244/#245/#253 | Diseño aditivo; Gate C bloqueado por state; runtime no ejecutado |
| PR de artefactos #192 | Locks, Dockerfiles, registry pins, OCI/SBOM verifier | PR #252; #245; #217/#218 para workflows | Parcial; builds Docker+Syft BLOCKED, #192 permanece abierto |
| #193 | Backup diario/off-host/secretos/restore | Runner, storage y autorización | Gate B BLOCKED; sin schedule/restore cronometrado |
| #194 | Métricas/alertas business y backup age | #192/#203 | Candidato #252 no instalado; drills pendientes |
| #217/#218 | Workflows sanitizados y orquestación humana | #192/#201/#203/#231 | No duplicar en artefactos; activación prohibida |
| #235 | Evidencia negativa de seguridad | #230/#224/#201/#203/#238 | CT637/Docker/IPv4/IPv6 runtime pendiente |
| #243 | Branch protection/review/checks | Configuración separada autorizada | OPEN; ausencia de checks no es PASS |

## Gates de ejecución

- **A — Review/reproducibility:** HEAD/base exactos, CI/local requerido, revisiones independientes, artefactos realmente reproducidos. Actualmente incompleto.
- **B — Existing QA protection:** manifiesto, baseline funcional, backup/off-host/restore y rollback revisados. Solo manifiesto estático disponible.
- **C — Expansion:** state autoritativo localizado; plan `0 add/1 change/0 destroy`, tags preservados y receta de disco guardada. Revisión independiente, Gate B, PO y ventana siguen obligatorios; no apply ejecutado.
- **D — Additive deployment:** proyectos/credenciales/DB/volúmenes separados, isolation efectiva, cero interferencia. No desplegado.
- **E — Integrated acceptance:** rehearsal 28, CRM/PostgreSQL completo, worker security, synthetic E2E, Sistenovo regression, monitoring/recursos y LSS-only cleanup. Local integration no equivale a Gate E.

HALT ante cualquier evidencia ausente obligatoria, regresión Sistenovo, fuga externa, plan create/replace/destroy o cambio posterior a revisión.
