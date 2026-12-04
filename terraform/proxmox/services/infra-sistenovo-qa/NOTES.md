# CT637 · Official Shared QA Environment

VMID 637 y hostname técnico `infra-sistenovo-qa`. Es el entorno oficial compartido
para proyectos compatibles y autorizados; la identidad histórica se conserva para
no romper IaC, DNS, monitorización ni scripts. La política y operación parten de
la [regla 13](../../.clinerules/13-ct637-qa-acceptance.md) y el
[runbook compartido](../../docs/runbooks/CT637-SHARED-QA.md).

## Estado verificado · 04/12/2026

Lectura estricta mediante PVE, sin cambios en runtime:

- `sistenovo-crm-qa`: running(10), persistente; base `sistenovo_qa` y volumen
  `sistenovo-crm-qa_qa_postgres` protegidos. [Runbook](runtime/README.md).
- `lss-integrated-qa`: running(12), aislado y con recursos propios.
  [README y evidencia](lss/README.md).
- `lss-migration-rehearsal`: running(1), exclusivamente desechable.
- `lxc-monitoring`: running(1), preservado.

Muestra puntual: 30 GiB rootfs con 20 GiB libres; 6.144 MiB RAM con 4.593
disponibles; 2.048 MiB swap sin uso. Revalidar antes de cargas intensivas y
coordinar sesiones. El check `runtime/lifecycle.sh check` devolvió
`Connection refused`; no se reiniciaron servicios ni se declara aceptación por
tener contenedores activos.

Acceso de lectura aprobado: SSH estricto a `pve` y `pct exec 637`. No desactivar
host checking, imprimir secretos ni ejecutar cambios imperativos. Los despliegues,
migraciones, cambios estructurales, operaciones destructivas y acciones externas
requieren el alcance autorizado correspondiente. Nuevos proyectos se incorporan
de forma aditiva, aislada, versionada y documentada; evaluar CT637 antes de
proponer otro entorno permanente.
