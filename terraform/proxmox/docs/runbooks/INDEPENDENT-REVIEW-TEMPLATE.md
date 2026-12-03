# Informe de revisión independiente

Publicar el informe en el PR. En el modelo A, vincularlo a la revisión
nativa. En el modelo B, usar un comentario identificado como revisión
técnica asistida por IA. Ver [regla 06](../../.clinerules/06-task-commit-closeout.md).

```markdown
## Revisión independiente

- Repositorio:
- Issue:
- PR:
- Rama base:
- SHA base:
- SHA head revisado:
- Vía: A · GitHub / B · sesión IA independiente
- Referencia de sesión o ejecución:
- Alcance y nivel de riesgo:
- Archivos inspeccionados:

## Resultados

- Funcionalidad:
- Seguridad:
- Arquitectura:
- Cumplimiento IaC:
- Cobertura de pruebas:
- Riesgos de regresión:
- Controles de calidad y evidencia:
- Bloqueos pendientes:
- Riesgo alto, si aplica: escenarios de fallo y abuso, límites de autorización,
  evidencias de aceptación y reversión con responsable y disparadores.

## Hallazgos

| Severidad | Evidencia y ubicación | Impacto | Resolución o seguimiento |
|---|---|---|---|

Veredicto: APPROVED / CHANGES_REQUESTED / BLOCKED
```

Usar severidades CRITICAL, HIGH, MEDIUM, LOW o INFORMATIONAL. Un hallazgo
CRITICAL o HIGH abierto impide integrar. Registrar pruebas ausentes y
distinguir resultados propios de la evidencia entregada por el autor.
