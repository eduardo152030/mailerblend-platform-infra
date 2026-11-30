#!/usr/bin/env bash
# Run on CT637 in the versioned Sistenovo QA checkout.
set -euo pipefail
uuid=${1:?synthetic execution UUID}
[[ $uuid =~ ^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$ ]]
cd "$(dirname "$0")/.."
compose=(docker compose --project-name sistenovo-crm-qa --env-file qa.env
         --file services/infra-composable-crm/compose/sistenovo-qa/compose.yml)
"${compose[@]}" exec -T postgres psql -X -qAt -U postgres -d sistenovo_qa \
  -v ON_ERROR_STOP=1 -v uuid="$uuid" <<'SQL'
BEGIN READ ONLY;
SELECT jsonb_build_object(
 'contact', to_jsonb(c) - 'notes',
 'forms', COALESCE((SELECT jsonb_agg(to_jsonb(f) - 'ip_address' - 'user_agent')
                     FROM formulario_web f WHERE f.contacto_id=c.id), '[]'),
 'opportunities', COALESCE((SELECT jsonb_agg(to_jsonb(o))
                             FROM oportunidades o WHERE o.contacto_id=c.id), '[]'),
 'history', COALESCE((SELECT jsonb_agg(to_jsonb(h))
                       FROM historial h WHERE h.contacto_id=c.id), '[]'),
 'utm', COALESCE((SELECT jsonb_agg(to_jsonb(u))
                   FROM parametros_utm u WHERE u.contacto_id=c.id), '[]'),
 'mail_deliveries', COALESCE((SELECT jsonb_agg(jsonb_build_object('sent',d.sent_at IS NOT NULL))
                               FROM crm_notifications.contact_delivery d WHERE d.contact_id=c.id), '[]')
)
FROM contactos c
WHERE c.email = 'qa-' || :'uuid' || '@example.com';
ROLLBACK;
SQL
"${compose[@]}" exec -T api python - "$uuid" <<'PY'
import json, sys, urllib.request
trace = sys.argv[1]
base = "http://mailpit:8025/api/v1/"
def get(path):
    with urllib.request.urlopen(base+path, timeout=4) as response:
        return json.load(response)
matched = []
for item in get("messages?limit=10")["messages"]:
    message = get("message/" + item["ID"])
    if trace in (message.get("Text") or ""):
        matched.append({"id": item["ID"], "subject": item["Subject"]})
print(json.dumps({"mailpit": matched}))
PY
