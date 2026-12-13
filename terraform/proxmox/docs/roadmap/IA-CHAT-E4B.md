# Fase 7 · IA local de texto · 13/12/2026

Plan autorizado en chat para CT630 y el predeterminado de CT631. Rama
`ops/ct630-gemma-e4b` desde ea53f5a8. Despliegue técnico verificado.
Queda pendiente la aceptación de usuario y la adopción en QA de LSS.

Usar [las recetas](../../scripts/ia-chat/README.md). El archivo suministrado
`/root/models/gemma-4-E4B-it-UD-Q4_K_XL.gguf` tiene SHA-256
`3cf61de12daa015ee0f7b68e7b7c541405bf220e1e942bad8b47cab827d7df80`.
Conservarlo al reconstruir CT630. No está en el volumen antiguo.
Puerto 8080, API /v1 y unidad systemd sin cambios. Visión desactivada.
Conservar /etc/llama/models.ini.before-e4b y los pesos de /models. Para
revertir, restaurar la configuración anterior de la rama base, comprobar
21 GiB disponibles antes de cargar y recuperar los valores de Compose y
las dos claves de config desde la copia de CT631, sin sobrescribir chats.

## Prueba real de llama-server

[Benchmark](../../scripts/ia-chat/bench-e4b.py) tras calentamiento, 344 tokens
de entrada sin caché y 128 de salida. Tasas informadas por timings.
CPU media del cgroup del servicio, 100 % por núcleo. RSS máximo observado
sumando sus procesos cada 100 ms, puede contar páginas compartidas dos veces.

| Hilos generación/prompt | Batch/ubatch | Prompt t/s | Generación t/s | CPU % | RSS KiB | Tiempo s |
|---|---|---:|---:|---:|---:|---:|
| 3/4 | 2048/512 | 13.427675 | 3.281668 | 199.56 | 5621288 | 64.35 |
| 4/4 | 512/256 | 16.097828 | 1.144414 | 217.35 | 5555220 | 132.38 |
| 2/4 | 512/256 | 16.213726 | 4.354355 | 199.14 | 5555224 | 50.47 |
| 2/4 repetición | 512/256 | 17.901800 | 4.037531 | 198.09 | 5555736 | 50.68 |

Se eligió 2/4 por tiempo total observado. Carga del host variable, sin
comparativa controlada contra 26B. Segunda aplicación sin reinicio en CT630
ni cambios en CT631. WebUI healthy, catálogo consultado desde WebUI con un
único ID gemma-4-e4b. Los chats que fijen IDs retirados requieren reselección.
98 pruebas LSS correctas en entorno temporal. Relay y workflows actualizados
solo en Git. No se ejecutó una conversación en navegador ni UAT.
