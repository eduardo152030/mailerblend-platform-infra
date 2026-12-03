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
