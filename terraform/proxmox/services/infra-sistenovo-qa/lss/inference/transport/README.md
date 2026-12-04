# Transporte de inferencia CT637 → CT630

Fase 7 · Wave 4. Propuesta de ejecución bajo revisión, vinculada a
[#297](https://github.com/eduardo152030/mailerblend-platform-infra/pull/297).
La IP de destino lógica aprobada es CT630 `192.168.1.67:8080`, limitada
a POST `/v1/chat/completions`. La conexión TCP de n8n termina en el router
interno que usa SSH existente al puerto 22 de CT630. El relay ejecuta la
solicitud final en `127.0.0.1:8080`. No se añade puerto LAN, dirección
pública, red en n8n ni regla de salida para contenedores.

## Material protegido y activación

El cambio modifica una entrada dedicada de acceso SSH privilegiado de
CT630. Requiere revisión reforzada del SHA y autorización de esa entrada
y del proceso persistente en CT637 antes de ejecutar. Nunca reutilizar
la clave administrativa del propietario como credencial del proceso.

1. En CT630 instalar `ct630-relay.py` y `places-inference.md` como
   root en `/opt/infra-llm/lss-qa/` con directorio 0700. Generar un
   token aleatorio dedicado en `qa-token`, modo 0600. Registrar el token
   en n8n como credencial cifrada Header Auth con cabecera
   `Authorization` y prefijo `Bearer `. Mantener la clave de llama.cpp
   en `/etc/llama/api.key`, bajo el control actual de CT630.
2. En CT637 provisionar usuario de sistema `lss-inference` sin login y
   generar una clave ED25519 dedicada para el servicio. Darle acceso
   de lectura a `/opt/lss-qa/inference/id_ed25519` y al fichero
   `known_hosts`, que contiene la clave pública de CT630 constatada
   por PVE. Instalar la unidad socket y el servicio versionados. Confirmar
   que el GID del worker Nginx en el router es 101 antes de usar
   `SocketGroup=101`. El directorio del socket debe permitir recorrido
   al router, y solo el grupo del router puede conectarse al socket.
3. En CT630 añadir una única clave pública dedicada al fichero de
   claves autorizadas que usa el sshd existente. Usar opciones exactas
   `restrict,from="192.168.1.74",command="/usr/bin/python3 -I /opt/infra-llm/lss-qa/ct630-relay.py"`.
   Conservar todas las demás entradas y guardar copia protegida. No
   modificar sshd, relajar su política ni otorgar shell, forwarding o
   permisos generales al cliente. Validar rechazo desde otro origen y
   a cualquier operación distinta del endpoint de inferencia.
4. Mientras se mantiene el lock de CT637, iniciar y verificar el socket
   dedicado. Aplicar el overlay `inference/transport/compose.yml` junto
   al overlay HTTPS ya activo para el router LSS. Marcar
   `/opt/lss-qa/inference/enabled` solo en la misma ventana para que
   lifecycle preserve ambos overlays. Confirmar vía Compose que el
   puerto 8090 carece de publicación y que las rutas de CRM y n8n
   conservan TLS y autenticación.
5. Conservar una exportación saneada del workflow actual y los IDs de
   credenciales existentes antes de importar
   [LssCommercialQa1 extendido](../../workflows/commercial-discovery-ai-qa.json).
   Asociar Header Auth de Signals Worker a Enrich with Places y la
   credencial dedicada a Analyze Evidence with CT630 mediante la
   interfaz nativa o su importación cifrada. Mantener el workflow
   inactivo y ejecutar desde el editor autenticado en una ventana QA.

## Límite y aceptación

Sólo Gemma ya cargado recibe inferencia. Si está dormido o descargado,
el relay devuelve 503. El calentamiento debe pasar la guarda de PVE
de 21 GiB y coordinarse con el operador CT630; el workflow no puede
cargar modelos. Se admite una conexión simultánea en el socket y
una inferencia por lock del relay. Se rechazan método, destino,
credencial, cuerpo y evidencia ajenos a la fixture. La respuesta
solo conserva el identificador de evidencia, un código de hipótesis
cerrado, la duración y el hash de señales. Pack y borrador permanecen
nulos. El rol de Kimi y el endpoint de importación se mantienen fuera
de esta intervención hasta el despliegue revisado de #289.

Registrar éxito desde el editor, modelo, duración, hash y ejecución,
junto con negativa de token inválido, modelo no cargado y rutas ajenas.
Confirmar que no hubo intentos nuevos de acción externa. Ante fallo,
deshabilitar la marca del overlay bajo el mismo lock, restaurar router
y workflow anterior, detener el socket y retirar únicamente la entrada
SSH dedicada de CT630. Conservar backups, credenciales y ejecuciones.
