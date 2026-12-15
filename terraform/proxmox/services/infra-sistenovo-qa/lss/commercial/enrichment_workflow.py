"""Build the QA Lead Enrichment & Conversation workflow (recovered historical graph).

Independent of Search & Invite. Runs every 15 min during 09:00-11:00 and 15:00-18:00
Europe/Madrid, Mon-Fri. Short executions; all state/timestamps live in CRM QA.
"""
import copy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import apply_research_workflow as qa

ROOT = Path("/opt/lss-qa/workflows")
BASE = "http://crm-api:8080/v1/linkedin-sourcing/service/"
SCHEDULE_CRON = "*/15 9-10,15-17 * * 1-5"


def build(profile: dict | None = None) -> dict:
    profile = profile or qa.QA
    nodes, links = [], {}

    def http(name: str, path: str, method: str = "GET", body: str | None = None, timeout: int = 15000) -> dict:
        params = {"method": method, "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth", "url": "=" + BASE + path, "options": {"timeout": timeout,
                  "redirect": {"redirect": {"followRedirects": False}}}}
        if body is not None:
            params.update(sendBody=True, specifyBody="json", jsonBody=body)
        node = {"name": name, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2,
                "position": [0, 0], "id": name.lower().replace(" ", "-"),
                "parameters": params, "credentials": {"httpHeaderAuth": {"id": "__CRM_ID__", "name": "CRM Import Token"}}}
        nodes.append(node)
        return node

    def code(name: str, js: str) -> dict:
        node = {"name": name, "type": "n8n-nodes-base.code", "typeVersion": 2,
                "position": [0, 0], "id": name.lower().replace(" ", "-"), "parameters": {"jsCode": js}}
        nodes.append(node)
        return node

    sched = {"name": "Schedule 09-11 & 15-18 Madrid", "type": "n8n-nodes-base.scheduleTrigger",
             "typeVersion": 1.2, "position": [0, 0], "id": "sched-enrich-416",
             "parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": SCHEDULE_CRON}]}}}
    nodes.append(sched)
    http("Get Enrichment Queue", "enrichment-queue")
    code("Has Accepted Leads?", "const items=$input.first().json.items||[];\nif (!Array.isArray(items)) throw Error(\'Invalid enrichment queue\');\nreturn items.length ? [{json:{items}}] : [];")
    split = {"name": "Split Leads", "type": "n8n-nodes-base.splitOut", "typeVersion": 1,
             "position": [0, 0], "id": "split-enrich-416", "parameters": {"fieldToSplitOut": "items"}}
    nodes.append(split)
    http("Conversation Check", "conversation-check", "POST", "={{ JSON.stringify({lead_id:$json.lead_id,inbound_text:$json.inbound_text||''}) }}")
    code("Prepare Research Evidence", """const lead=$input.first().json;
if (!lead || !lead.accepted_at) throw Error('Acceptance required before research');
return [{json:{lead, places_body:{company:lead.company,pack:lead.pack}}}];""")
    http("Enrich with Places", "../leads/places-research", "POST", "={{ JSON.stringify($json.places_body) }}")
    http("Analyze Evidence with CT630", "../inference/analyze", "POST", "={{ JSON.stringify({lead_id:$json.lead.lead_id,evidence:$json}) }}", timeout=435000)
    http("Save Research & Draft", "../leads/" + "{{ $json.lead.lead_id }}/research-evidence/service", "POST",
         "={{ JSON.stringify($json.request) }}")
    http("Get Active Conversations", "conversation-queue")
    code("Split Conversations", "const items=$input.first().json.items||[];\nreturn items.map(x=>({json:x}));")
    http("Reply Gate", "conversation-check", "POST", "={{ JSON.stringify({lead_id:$json.lead_id,inbound_text:$json.inbound_text||''}) }}")
    http("Request EVA Owner Alert", "owner-notification", "POST", "={{ JSON.stringify({lead_id:$json.lead_id,intent:$json.intent}) }}")

    def chain(*names):
        for left, right in zip(names, names[1:]):
            links[left] = {"main": [[{"node": right, "type": "main", "index": 0}]]}

    chain("Schedule 09-11 & 15-18 Madrid", "Get Enrichment Queue", "Has Accepted Leads?", "Split Leads", "Prepare Research Evidence",
          "Enrich with Places", "Analyze Evidence with CT630", "Save Research & Draft")
    links["Schedule 09-11 & 15-18 Madrid"]["main"].append([{"node": "Get Active Conversations", "type": "main", "index": 0}])
    chain("Get Active Conversations", "Split Conversations", "Reply Gate")
    links["Reply Gate"] = {"main": [[{"node": "Request EVA Owner Alert", "type": "main", "index": 0}]]}
    return {
        "name": "2. Lead Enrichment & Conversation (QA)",
        "nodes": nodes,
        "connections": links,
        "settings": {"timezone": "Europe/Madrid"},
        "active": False,
    }


if __name__ == "__main__":
    import socket
    if socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("CT637 only")
    w = build()
    qa.TARGET, qa.NAME = "LssLeadEnrich416v1", w["name"]
    qa.apply(qa.qa_payload(w) if hasattr(qa, "qa_payload") else json.dumps([w]).encode(), Path("/opt/lss-qa/backups"), apply=False)
