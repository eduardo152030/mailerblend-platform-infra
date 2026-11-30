# CT 637 · Sistenovo QA

Contenedor Debian sin privilegios para Docker Compose. Alojará el build de
preview, el handler de leads, CRMAPI, PostgreSQL, GoTrue, CRM UI, worker y
Mailpit. El inventario vivo del 30/11/2026 mostró el VMID 637 libre y espacio
suficiente en local-lvm. Revalidar al aplicar. El acceso HTTPS será privado
y la base se reconstruirá con migraciones y fixtures sintéticos.
