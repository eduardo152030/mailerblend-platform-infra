# CRM Sistenovo QA · R2-B

Stack para CT103 con proyecto, base nueva `sistenovo_qa`, redes y volumen
dedicados. No usa CT9618, backups ni datos de clientes. PostgreSQL, GoTrue,
API, UI, worker y Mailpit permanecen en red interna. Único puerto publicado:
proxy HTTP ligado a loopback, por defecto 18095. Un destino TLS separado
debe autorizarse e implementarse por su workflow IaC. Mailpit no se publica.

Aplicar las migraciones de initialize.sh únicamente al crear la base. Los
usuarios y los secretos son sintéticos. Usar el procedimiento R2-D para
aprovisionar. La notificación al crear un contacto nuevo se envía a Mailpit,
sin relay comercial. La UI usa el código real de CRM; /auth/v1 y /_svc tienen
proxy de mismo origen. No configurar conversiones ni credenciales de ads.

El smoke ejecutado en un proyecto desechable de CT103 acreditó migraciones
de base nueva, readiness CRMAPI con db=ok, salud GoTrue, red interna y cero
publicaciones para los servicios de datos. El proxy puede comenzar a servir
antes de que GoTrue termine de inicializar. Esperar las dos sondas HTTP.
La aceptación autenticada y el recorrido desde API Gateway quedan pendientes.
