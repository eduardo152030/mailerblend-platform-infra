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

## Fase 7 · Visión CT630 · 14/12/2026

Plan autorizado en chat, Codex, rama ops/ct630-vision, worktree /tmp/ct630-vision,
base 40b3e696a37846edf31d0d7368a209f724dd7f93. Alcance exclusivo CT630
(scripts/ia-chat y services/infra-llm), seguimiento compartido en docs/roadmap.
Reproducir ambos GGUF, activar el proyector y medir visión sin cambiar el perfil.

**DONE técnico en CT630.** Sustituye la restricción de solo texto del 13/12.
[Despliegue](../../scripts/ia-chat/deploy-e4b.sh) y
[aprovisionamiento](../../scripts/ia-chat/provision-e4b.py) verificados.
Los dos archivos ya presentes coincidían con los SHA-256 de la revisión
fijada de Unsloth. En una reconstrucción ejecutar la receta de ia-chat
con acceso HTTPS a Hugging Face. El disco raíz no es un volumen persistente.
Se probó la recuperación local con descargas simuladas, sin destruir CT630.
Ante discrepancia el instalador se detiene y conserva el archivo.

Reinicio del router de PID 3239766 a 3300361. El proceso de inferencia
recibió `--mmproj /root/models/mmproj-gemma-4-E4B-it-f16.gguf`, hilos 2/4,
batch 512 y ubatch 256. La unidad no cambió. La primera comprobación falló
por usar loopback en 8080 y no revirtió el preset. Se sustituyó la trampa
ERR por control explícito. Para volver a texto, restaurar con autorización
el preset guardado en /etc/llama/models.ini.before-vision y reiniciar
bajo el bloqueo de solicitudes. No se forzó un fallo en producción.

`/props?model=gemma-4-e4b` devolvió `modalities.vision=true`. El router sin
selector no anuncia modalidades. [Prueba](../../scripts/ia-chat/bench-vision.py)
del 14/12/2026, PNG 256 × 256, dos mitades sin mencionar colores en la
pregunta, POST /v1/chat/completions, 108 tokens de entrada, 0 en caché y 3
de salida. RSS agregado del servicio cada 100 ms, con posible doble conteo
de páginas compartidas. Latencia hasta recibir la respuesta completa.

| Acceso | Respuesta | Segundos | Pico RSS KiB |
|---|---|---:|---:|
| Mantenimiento 127.0.0.1:8081 bajo request.lock | Red blue | 13,119 | 6531012 |
| Compartido 192.168.1.67:8080 tras liberar el bloqueo | Red blue | 14,810 | 6536644 |
| Mantenimiento, reaplicación final | Red blue | 14,391 | 6542276 |

Reaplicación sin cambios de preset, unidad ni PID. Para repetir la prueba
externa al backend, ejecutar dentro de CT630 `python3 bench-vision.py shared`
con el script del repositorio. Revisión e integración pendientes.

[PR #432](https://github.com/eduardo152030/mailerblend-platform-infra/pull/432) · pendiente de revisión.

Ronda review-01 desde c11e4bf71863b0e7186934ba25211998a97d7698.
El propietario autorizó fusión y producción para CT630. Se protege el estado
previo ante HALT y se rechazan divergencias de unidad en instalaciones existentes.
