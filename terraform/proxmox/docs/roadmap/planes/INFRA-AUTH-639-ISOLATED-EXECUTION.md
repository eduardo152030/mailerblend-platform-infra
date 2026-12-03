# Fase 7 · Alta aislada CT639 (#185)

3 de diciembre de 2026, Europe/Madrid. [Issue #185](https://github.com/eduardo152030/mailerblend-platform-infra/issues/185)
· [Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183).
Rama `feat/infra-auth-isolated-639`, worktree `/tmp/infra-auth-isolated-639`,
base `d9d5cf739b007c989cd090fc159ad36002756830`.
[ADR](INFRA-AUTH-ADR-PROPOSAL.md) · [Investigación histórica](INFRA-AUTH-185-DEPLOYMENT-READINESS.md).

El propietario autorizó provisionar exclusivamente CT639 y comenzar el
servicio aislado tras revisión reforzada y aceptación final de SHA y plan.
Se difieren el respaldo externo y PITR operacional a [#250](https://github.com/eduardo152030/mailerblend-platform-infra/issues/250).
Inventario aprobado: Debian 12, 2 vCPU/2048 MiB/512 MiB/12 GiB local-lvm,
vmbr0 DHCP, MAC 02:4D:42:00:06:39. GoTrue v2.197.0 y PostgreSQL 16.11.
No reservar una IP fija. Confirmar el lease tras el alta. Estabilidad
de IP y recuperación real siguen como puertas de #188.

1. Revalidar VMID, MAC, capacidad y acceso. Preparar plan privado de
   alcance único. Comprobar create CT639 y ausencia de modificaciones,
   eliminaciones o recreaciones. Registrar el hash y el SHA de
   implementación sujetos a revisión.
2. Una vez aceptados, aplicar exclusivamente ese plan. Descubrir por
   SSH estricto a PVE la concesión del CT, cotejar MAC, gateway y rutas,
   probar SSH del propietario y registrar la IP.
3. Preparar Docker y nftables según el [runbook de alta](../../runbooks/NEW-LXC-PROVISIONING.md)
   y aplicar el [servicio](../../../services/infra-auth/README.md)
   con secretos sintéticos. Instalar únicamente health, métricas y
   exportadores autorizados. Perfil base sin backup externo y con WAL
   local y durabilidad normal de PostgreSQL.
4. Verificar límites, Docker, ambos healthchecks, login/refresh/revocación,
   Mailpit, volumen persistente tras reinicio y red interna sin acceso a
   PostgreSQL de CT618. Verificar visibilidad de monitorización, segunda
   aplicación de Compose y plan repetido sin cambios no deseados.
5. Conservar evidencia y cerrar #185 solo con aceptación de CT real.
   #187 es exclusivamente compatibilidad no productiva tras esa
   aceptación. Si falla el alta, detener infra-auth y preservar datos.
   No destruir el CT ni activar tráfico real.

## Plan y preflight de esta ronda

Terraform 1.14.3 / bpg 0.94.0, estado de operación leído sin apply
y TLS verificado. Plan real acotado: una creación de CT639, cero updates y
cero deletes, sin bind. SHA256
`26792b2460f0c2e01c23e1bf85cbe73532e4d77349fbc932d1061f01c2de26cb`.
Binario y variables en staging privado fuera de Git. Estado de
operación sin cambios.
PVE confirmó VMID libre, cero colisiones de MAC, plantilla Debian 12,
22.465 MiB disponibles, 9.581 MiB libres de swap, thin pool al 68,94 %
de datos y 2,82 % de metadatos. Revalidar justo antes del apply.

Plan final usa el flujo de sesión efímera del runbook para la guarda
keyctl de PVE 8.3 y el estado de operación, con API autenticada
comprobada y sin credenciales persistidas en Git. Antes de aplicar,
verificar nuevamente el hash, SHA, estado y VMID, renovar la sesión
efímera y usar el mismo binario con TLS verificado. El wrapper legado
que genera y aplica otro plan en un paso queda fuera de esta aceptación.

Base reconciliada: `9e587283b23dc1d658cf0988240abe87ac222ba4`.
El plan anterior se sustituye por el de esta ronda.

## Resultado de alta y convergencia · 3 de diciembre de 2026

#251 integrado en `4742a407a00efd70004a44d1dc5dc1f82a302dfc`. El
plan aceptado añadió CT639 exclusivamente. PVE verificó Debian 12,
2 vCPU/2048 MiB RAM/512 MiB swap/12 GiB local-lvm, modo no privilegiado,
MAC aprobada y DHCP `192.168.1.75/24`. El bootstrap versionado verificó
la llave SSH del propietario mediante identidad obtenida desde la
consola PVE confiable. La concesión es observada, no reservada.

El segundo plan inicial solo quitaría la etiqueta automática de IP
de PVE. Se registra la IP observada en el inventario manteniendo DHCP
para converger sin apply correctivo. El Debian nuevo carece de Docker.
El instalador existente se amplía de forma acotada para aceptar
infra-auth. El bootstrap de servicio versionado prepara secretos
sintéticos, ACL nft, unidades y Compose. La ejecución queda pendiente
de revisar y aceptar el SHA de esta nueva automatización.

Con la IP observada declarada, el plan dirigido posterior verificó
cero acciones. La ficha generada sigue basada en su captura histórica;
la evidencia de creación vigente está en este plan. Sin apply de
reconciliación ni ejecución del bootstrap ampliado.
