# Ignorar todo el output local de reasoning-content

4 de diciembre de 2026, Europe/Madrid. Fase 7. Estado: **PROPUESTA**.
Ronda `implementation`; base `3c83eb5810bee7694395ecc267dbdb0402944c49`;
rama `chore/ignore-reasoning-content`; worktree
`/home/jainer/work/mailerblend-platform-infra-ignore-reasoning`. [PR #272](https://github.com/eduardo152030/mailerblend-platform-infra/pull/272).

## Alcance

Sustituir el patrón limitado `/reasoning-content/Diff/*.diff` por
`/reasoning-content/` en `terraform/proxmox/.gitignore`, archivo específico del
módulo. El `.gitignore` raíz sigue aplicando al resto del repositorio; no se
duplica la regla ni se modifica `.clineignore`.

No se borran outputs, evidencias ni worktrees. No hay archivos bajo
`terraform/proxmox/reasoning-content/` rastreados por Git, por lo que no se
requiere `git rm --cached`.

## Criterios y pruebas

- `git check-ignore` acepta archivos de cualquier subdirectorio y extensión bajo
  `reasoning-content`, no solo diffs.
- Un archivo documental normal fuera de ese directorio no queda ignorado.
- `git ls-files terraform/proxmox/reasoning-content` permanece vacío.
- `git diff --check` y revisión de alcance/secretos PASS.

Riesgo bajo: higiene de archivos locales, sin cambios de runtime ni autorización.
La integración conserva la revisión independiente exigida por la regla 06.
