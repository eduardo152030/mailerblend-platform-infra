# Epic — Extraer crm-auth a infra-auth

[Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183).

Fase 7 · Proxmox/IaC y CRM · P2 · TODO.
[Auditoría y propuesta](INFRA-AUTH-EXTRACTION-AUDIT.md). Objetivo: separar
el ciclo de vida de GoTrue y su estado de identidad del CT618 manteniendo
el contrato CRM. Dex/Outline, consolidación de proveedores, rotaciones y
actualizaciones de versión quedan fuera. Relacionados #25, #68, #96 y #97.
El Epic se cierra con todos los hijos aceptados y una prueba aprobada
de autenticación con CT618 detenido. Todos los hijos requieren revisión,
evidencia sin datos sensibles y decisión del propietario antes de ejecutar
cambios productivos. Cada PR incluye pruebas, enlace al plan y reversión.

## 1. chore: cerrar inventario y ADR de identidad

[Issue #184](https://github.com/eduardo152030/mailerblend-platform-infra/issues/184).

Objetivo y contexto: formalizar el alcance GoTrue y el contrato de identidad
tras comprobar consumidores y dependencias de PostgreSQL. Depende de la
auditoría. Alcance: leer catálogos SQL de auth, owners/grants, alcance de
sesiones, tráfico agregado, contratos y dependencias. Excluye escritura,
federación y cambios de credenciales. Rutas: inventory/services,
compose/crm-auth y docs/roadmap/DECISIONS.md. Seguridad: salida por recuentos,
sin valores privados. Pruebas y aceptación: matriz de consumidores validada,
UUID/audiencia/issuer documentados, SLO/RTO/RPO y backend aprobados.
Reversión: revertir solo la documentación. Done con ADR aprobada.

## 2. feat: aprovisionar infra-auth aislado con IaC

[Issue #185](https://github.com/eduardo152030/mailerblend-platform-infra/issues/185).

Objetivo: CT y Compose reproducibles, según ADR e inventario, sin tráfico
productivo. Depende de #184 y del PASS de #186. Alcance: Terraform, red/firewall, GoTrue fijado por
digest, PostgreSQL, custodia, CA, SMTP y persistencia. Excluye corte, cambio de
issuer y Dex. Rutas: inventory/services, módulos Terraform y services.
Seguridad: accesos limitados, secretos privados, DB sin puerto público.
Pruebas: plan acotado, health, segunda aplicación estable, TLS y arranque.
Reversión: retirar solo tras confirmar ausencia de tráfico y preservar
volúmenes. Done con checkout reproducible y entorno aislado validado.

## 3. chore: ensayar transferencia y restauración de la identidad CRM

[Issue #186](https://github.com/eduardo152030/mailerblend-platform-infra/issues/186).

Objetivo: recuperar estado completo y validar rollback con escrituras.
Depende del ADR aprobado en #184. El ensayo efímero precede al CT permanente #185. Alcance: backup cifrado externo, roles/DDL, dependencias,
estado de sesión, credenciales y verificación de UUID; ensayo de delta y
reversión. Excluye escrituras en CT618 y copia de secretos a Git.
Rutas: crm-auth/rehearsal, recovery y plan. Seguridad: restauración aislada
y custodia de copias/material criptográfico. Pruebas: estado coherente,
restauración limpia, tiempo y pérdida medidos bajo RTO/RPO, sin duplicados.
Reversión: preservar copia inicial y desechar solo entorno de ensayo tras
revisión. Done con resultados repetibles y reversión aprobada.

## 4. feat: verificar contrato de consumidores y observabilidad de infra-auth

[Issue #187](https://github.com/eduardo152030/mailerblend-platform-infra/issues/187).

Objetivo: certificar compatibilidad antes del tráfico real. Depende de 2 y 3.
Alcance: pruebas de rutas, claims, refresh/reset/logout, cuentas y regresión
Outline; sondas, panel y alertas. Excluye cortar tráfico. Rutas:
compose/crm-ui, compose/crm-api, services/infra-prom, services/infra-knowledge.
Seguridad: sujetos y correo de prueba, sin tokens en evidencia.
Pruebas: matriz del plan, alerta y recuperación observadas, rollback de
monitoreo ensayado. Reversión: revertir targets de prueba y configuración
aislada. Done con aceptación de propietarios de consumidores.

## 5. feat: conmutar crm-auth preservando identidad y probar independencia

[Issue #188](https://github.com/eduardo152030/mailerblend-platform-infra/issues/188).

Objetivo: trasladar tráfico al nuevo CT manteniendo el origen. Depende de
1–4 y autorización de ventana. Alcance: freeze, delta, único escritor,
conmutación CT109, observación y prueba controlada con CT618 detenido.
Excluye retirada de legacy y cambios en Outline/Dex. Rutas: proxy CRM,
runbooks y plan. Seguridad: backup pre-corte, ACL, TLS y umbrales acordados.
Pruebas: contrato extremo a extremo, identidad, SMTP, monitoreo y
desacoplamiento aceptados. Reversión: restaurar upstream y reconciliar
estado según escrituras y RPO. Done con aceptación técnica y del propietario.

## 6. chore: retirar despliegue antiguo y entregar operación

[Issue #189](https://github.com/eduardo152030/mailerblend-platform-infra/issues/189).

Objetivo: retirar GoTrue legacy una vez finalice la observación. Depende de
5 y permiso específico. Alcance: limpiar Compose, targets y documentación,
preservar respaldos e imágenes conforme a retención. Excluye eliminar
PostgreSQL CRM o purgar copias por defecto. Rutas: compose/crm-auth,
infra-prom y docs/runbooks. Seguridad: revisar dependencias y retención.
Pruebas: IaC converge, CRM y Outline funcionales, restauración vigente.
Reversión: republicar artefactos versionados y restaurar desde copia
aprobada. Done con aceptación y entrega de guardia.
