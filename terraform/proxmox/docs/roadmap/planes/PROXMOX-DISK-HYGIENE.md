# Higiene de disco de Proxmox

Rama `ops/proxmox-disk-hygiene`, worktree `/tmp/mailerblend-proxmox-disk-hygiene`,
base `861d919dc8e657c3452151d3befa54d69fd94a03`.
[PR #410](https://github.com/eduardo152030/mailerblend-platform-infra/pull/410).

El incidente de CT 637 motiva retención segura, caché compartida, límites de
logs y temporales, y validación posterior. El alcance es código y CI local
al repositorio. La aceptación exige pruebas sintéticas sobre releases
referenciadas, estado ajeno, fallo de salud y presión de disco. El despliegue
y la comprobación en CT 637 se harán mediante el flujo IaC aprobado.

## Evidencia local y aceptación pendiente

- Se identificaron diez archivos de providers versionados bajo `.terraform/`.
  La entrega retira esas entradas y añade una aserción del índice en CI.
- Siete pruebas de almacenamiento y temporales aprobadas. Compose se validó
  con valores sintéticos. Terraform inicializó con lockfile de solo lectura y
  validó con un `TF_DATA_DIR` vacío y los tres providers enlazados a la caché.
- El inventario generado presenta una diferencia que también falla en el
  checkout base. Una prueba independiente de PromQL requiere la copia
  privada de `promtool` ausente en este entorno.
- Pendiente de CI y de aceptación en CT637 mediante el flujo IaC aprobado.
  Las releases históricas requieren inventario de datos y referencias antes
  de ampliar la limpieza a árboles sin sello.
