# Fase 7 · CT631 bajo demanda · 15/12/2026

Fase B aprobada. Rama `ops/ct631-on-demand`, worktree `/tmp/ct631-demand`, base `cefb836da89175e197963f7b07c0bd9b592e1e14`.
Verificar Docker sin arrancar WebUI. Mantener la sonda y limitar la excepción a
`infra-webui-0`. Validar con promtool, respaldar los dos archivos de CT610,
aplicar y recargar por HUP. Ante fallo restaurar ambos y repetir HUP.
Comprobar reglas, sonda y CT630. Sin cambios en el LLM ni en aplicaciones.

Antes de cada ventana de uso cambiar `expected_active` a true en el inventario
y publicar la etiqueta correspondiente en el catálogo de CT610. Al terminar,
volver a false. Así, incluso si desaparece el contenedor durante la ventana,
el fallo genera WARNING tras dos minutos. Fuera de ventana se sigue midiendo
la salud. La ventana es explícita e independiente del estado de Docker.

## Comprobaciones

Desde `services/infra-prom`, ejecutar `promtool test rules tests/webui.yml`.
PASS local con v3.12.0 para reposo, fallo durante uso, recuperación, CT630
y catálogo sin etiqueta. El inventario reproduce el destino de WebUI.
Publicar primero las reglas y después el catálogo de destinos. La falta de
etiqueta conserva CRITICAL. Verificar que la sonda sigue presente en CT610.

[PR #436](https://github.com/eduardo152030/mailerblend-platform-infra/pull/436) · pendiente de despliegue.
