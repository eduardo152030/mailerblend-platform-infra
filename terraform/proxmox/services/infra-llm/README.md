# infra-llm — CT 630

Debian 12 sin privilegios; 4 CPU, 22528 MiB RAM, 1024 MiB swap, raíz16GiB.
llama.cpp nativo CPU AVX2, sin Docker. Configuración canónica en `config/` y
`systemd/`; recetas compartidas en [ia-chat](../../scripts/ia-chat/README.md).
Terraform: `svc["infra-llm"]`, declaración `inventory/services/infra-llm.yml`.

DHCP observado192.168.1.67, MAC BC:24:11:6F:79:36. Reservar en router antes de
confiar en persistencia de IP. API `http://192.168.1.67:8080/v1`, clave600 en
`/etc/llama/api.key`. El router precarga únicamente `gemma-4-e4b` para texto e imágenes.
El GGUF de /root/models usa la plantilla incorporada. Contexto 16384 en dos slots,
reposo 3600 s. El volumen /models conserva los pesos anteriores para reversión.
Véanse [plan y mediciones](../../docs/roadmap/IA-CHAT-E4B.md).
No consultar automáticamente `/metrics?model=...`: puede cargar un modelo.

Node Exporter nativo9100; CPU exclusivamente cgroup v2 textfile, collector.cpu
inactivo y RAM LXCFS. cAdvisor N/A explícito. Blackbox `/health` sin inferencia.
Informe, riesgos y evidencias: [ejecución](../../docs/roadmap/IA-CHAT-EXECUTION-2026-11-13.md).
