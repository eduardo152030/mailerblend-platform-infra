# ADR propuesta · Revisión independiente y delegación de integración

3 de diciembre de 2026, Europe/Madrid. Fase 7.
[Issue #241](https://github.com/eduardo152030/mailerblend-platform-infra/issues/241),
rama `docs/independent-review-governance`, worktree `/tmp/infra-review-governance`,
base y SHA inicial `f56f64bf01a38dcd7d12c61cdf55ef89dc8df7bc`.

## Decisión y alcance

Se autorizó preparar un modelo para propietario único con separación
técnica entre implementación, revisión y decisión de integrar. Conservar
revisión nativa cuando haya identidad independiente y admitir revisión IA
realmente separada, trazada al SHA, cuando las reglas efectivas lo permitan.
Los niveles de riesgo determinan pruebas y guardas adicionales. La
[regla 06](../../../.clinerules/06-task-commit-closeout.md) es la fuente
operativa; la [plantilla de revisión](../../runbooks/INDEPENDENT-REVIEW-TEMPLATE.md)
normaliza la evidencia. La autorización del propietario y el veredicto son
actos distintos.

[PR #242](https://github.com/eduardo152030/mailerblend-platform-infra/pull/242).

## Evidencia y adopción

En GitHub, la API de protección clásica respondió «Branch not protected»
y las reglas efectivas de main devolvieron una lista vacía. Los workflows
existentes están acotados por rutas y no definen una revisión alternativa.
No se cambian reglas, permisos, workflows ni protecciones de GitHub.
El cambio de gobernanza es de riesgo alto y exige revisión independiente
e integración conforme a la regla 06 vigente en main. El texto propuesto
no puede aprobar su propia adopción. La cuenta autora no puede emitir una
aprobación nativa del propio PR. Si falta un mecanismo admisible, el
propietario debe obtener la revisión de otra identidad autorizada o
formalizar por un cauce de enmienda válido la política vigente.

Criterios: revisión verificable del SHA, coherencia entre AGENTS y las
reglas 03/06, plantilla aplicable, clasificación de riesgo, límites de
producción, controles GitHub intactos y verificación de origin/main.
Reversión: revertir la enmienda por un PR conforme a la política vigente
en ese momento. Verificar la adopción y su SHA en origin/main, registrar
el resultado en #241 y solo entonces desbloquear la revisión de #182
en una sesión independiente.
#236 y #186 conservan sus dependencias de integración y aceptación.

## Enmienda propuesta · independencia tras reconciliación y worktree obligatorio

4 de diciembre de 2026, Europe/Madrid. El propietario autorizó preparar la
enmienda, no integrarla. Estado: **PROPUESTA**. Ronda `implementation`; base
`7bafdfe676df640d110bbea26d7dff863d1047a3`; rama
`docs/review-independence-worktree-clarification`; worktree
`/home/jainer/work/mailerblend-platform-infra-review-independence`. [PR #268](https://github.com/eduardo152030/mailerblend-platform-infra/pull/268).

La retrospectiva de #164 y de las reconciliaciones #171/#166/#152 mostró que
una misma sesión resolvió conflictos y después calificó su propio resultado
como revisión independiente. Aunque no se identificaron defectos funcionales,
la separación exigida por la regla 06 no era inequívoca. La enmienda lo
corrige sin reabrir #241 ni revertir automáticamente los merges históricos.

### Alcance y criterios

- La regla 06 invalida la independencia tras crear commits, resolver
  conflictos, actualizar base, regenerar contenido o remediar el PR.
- La aceptación exacta del propietario no sustituye una revisión independiente
  válida. Los PR de riesgo alto con conflictos siguen una única secuencia de
  reconciliación, validación, revisión, aceptación del SHA final y merge.
- La regla 03 exige worktree para toda escritura, artefacto, staging o commit;
  limita el checkout principal a lectura, GitHub sin edición, merges remotos
  sin reconciliación y sincronización segura de `main`.
- La gobernanza se evalúa desde `origin/main` actualizado cuando difiere del
  checkout, sin modificar este último.

### Pruebas y adopción

`git diff --check`, enlaces locales y comprobación del contenido obligatorio.
Sin pruebas de runtime ni operaciones AWS/CT637 por ser documentación. Al ser
una reforma de gobernanza, requiere revisión independiente de otra sesión y
aceptación posterior del propietario para el SHA final conforme a la regla 06
vigente en `main`; este texto no habilita su propia integración. Reversión:
revert del merge mediante PR bajo la política vigente, sin recuperación de
infraestructura.
