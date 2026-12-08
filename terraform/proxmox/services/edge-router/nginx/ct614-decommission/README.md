# CT614 · retirada acotada del vhost CT109

Candidato local, **no desplegado**. El vhost activo fue leído con SSH estricto y
`pct exec 109 -- cat` el 08/12/2026. SHA-256 activo:
`31d6ed2b00e0bb7a746ad7e53e1a33f6c013ebe506cb50097e83796def8db3ac`.

El candidato devuelve `410 Gone` en `/` y `/preview/`, sin upstream CT614.
Conserva TLS, redirección HTTP y exactamente estos upstreams compartidos:

- `/orbit/healthz` → `http://192.168.1.117:18088/healthz` (CT617).
- `/orbit/ingest` → `http://192.168.1.117:18088/ingest` (CT617).

No se modifica `docs/inventory/routing-observed.json`: es evidencia histórica,
no una declaración del estado futuro. El destino activo solo existe en
`/etc/nginx/sites-enabled/edge.nucleotecnologico.es.conf`; no se encontró una
fuente IaC previa equivalente para este vhost. Este directorio es la fuente
candidata, con guarda de hash para impedir aplicar sobre drift.

## Puerta de aplicación y rollback

Requiere autorización específica de CT109 tras revisión del SHA del PR, backup
completo CT614 verificado y el Plan Terraform aprobado. Desde PVE, copiar este
directorio a CT109 con el procedimiento SSH estricto existente y ejecutar allí:

```bash
bash apply.sh --approved-reload
```

El script exige el hash activo revisado, crea backup privado, ejecuta `nginx -t`
antes y después, recarga una sola vez y valida los upstreams CT617. Ante fallo
usa `restore.sh` con el backup impreso. No ejecutar durante la revisión local.
Después comprobar HTTP 410 en rutas retiradas y salud/ingest CT617 sin enviar
payloads reales, además de los demás vhosts y del estado Prometheus.

La restauración del servicio CT614 no forma parte del rollback de Nginx: este
solo recupera el vhost previo. El rollback completo exige restaurar el backup
LXC autorizado y los catálogos Prometheus previos.
