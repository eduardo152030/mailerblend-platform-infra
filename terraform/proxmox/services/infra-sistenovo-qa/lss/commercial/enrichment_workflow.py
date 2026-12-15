"""Build the QA Lead Enrichment & Conversation workflow (recovered historical graph).

Independent of Search & Invite. Runs every 15 min during 09:00-11:00 and 15:00-18:00
Europe/Madrid, Mon-Fri. Short executions; all state/timestamps live in CRM QA.
"""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import apply_research_workflow as qa

ROOT = Path("/opt/lss-qa/workflows")
BASE = "http://crm-api:8080/v1/linkedin-sourcing/service/"
SCHEDULE_CRON = "*/15 9-10,15-17 * * 1-5"


def build(profile: dict | None = None) -> dict:
    profile = profile or qa.QA
    nodes, links = [], {}

    def http(name: str, path: str, method: str = "GET", body: str | None = None, timeout: int = 15000):
        params = {"method": method, "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
                  "url": "=" + BASE + path, "options": {"timeout": timeout, "redirect": {"redirect": {"followRedirects": False}}}}
        if body is not None:
            params.update(sendBody=True, specifyBody="json", jsonBody=body)
        nodes.append({"name": name, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2,
                      "position": [0, 0], "id": name.lower().replace(" ", "-"), "parameters": params,
                      "credentials": {"httpHeaderAuth": {"id": "__CRM_ID__", "name": "CRM Import Token"}}})

    def code(name: str, js: str):
        nodes.append({"name": name, "type": "n8n-nodes-base.code", "typeVersion": 2,
                      "position": [0, 0], "id": name.lower().replace(" ", "-"), "parameters": {"mode": "runOnceForEachItem", "jsCode": js}})

    def split(name: str):
        nodes.append({"name": name, "type": "n8n-nodes-base.splitOut", "typeVersion": 1,
                      "position": [0, 0], "id": name.lower().replace(" ", "-"), "parameters": {"fieldToSplitOut": "items"}})

    def branch(name: str, left: str):
        nodes.append({"name": name, "type": "n8n-nodes-base.if", "typeVersion": 2.2, "position": [0, 0],
                      "id": name.lower().replace(" ", "-"), "parameters": {"options": {}, "conditions": {
                          "options": {"caseSensitive": True, "typeValidation": "strict", "version": 2}, "combinator": "and",
                          "conditions": [{"id": name + "-cond", "leftValue": left, "rightValue": "",
                                          "operator": {"type": "boolean", "operation": "true", "singleValue": True}}]}}})

    nodes.append({"name": "Schedule 09-11 & 15-18 Madrid", "type": "n8n-nodes-base.scheduleTrigger",
                  "typeVersion": 1.2, "position": [0, 0], "id": "sched-enrich-416",
                  "parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": SCHEDULE_CRON}]}}})
    http("Get Enrichment Queue", "enrichment-queue")
    split("Split New Acceptances")
    http("Get Active Conversations", "conversation-queue")
    split("Split Active Conversations")
    nodes.append({"name": "Merge Queues", "type": "n8n-nodes-base.merge", "typeVersion": 3,
                  "position": [0, 0], "id": "merge-enrich-416",
                  "parameters": {"mode": "append", "numberInputs": 2}})
    branch("Is New Acceptance?", "={{ $json.accepted_at !== undefined }}")
    http("Enrich with Places", "../leads/places-research", "POST", "={{ JSON.stringify({company:$json.company,pack:$json.pack}) }}")
    http("Enrich with PageSpeed", "../leads/pagespeed-research", "POST", "={{ JSON.stringify({company:$json.company,pack:$json.pack}) }}")
    code("Combine Research Evidence", r"""const lead=$('Split New Acceptances').item.json;
const places=$('Enrich with Places').item.json||{};
const psi=$input.item.json||{};
return {json:{lead_id:lead.lead_id,lead,evidence:{places,pagespeed:psi,company:lead.company,pack:lead.pack,
 kb_example:lead.example_message,kb_instructions:lead.instructions,kb_services:lead.services_included,
 signal_hash:places.signal_hash||lead.lead_id}}};""")
    http("Analyze Evidence with CT630", "../inference/analyze", "POST",
         "={{ JSON.stringify({lead_id:$json.lead_id,evidence:$json.evidence}) }}", timeout=435000)
    code("Build Research & Draft Request", r"""const lead=$('Split New Acceptances').item.json;
if (!lead.accepted_at) throw Error('Acceptance required');
if (!draft || draft.length < 20 || /\{nombre\}/.test(draft)) throw Error('Personalized draft required');
const req={evidence_type:'COMMERCIAL_RESEARCH',evidence_id:$json.place_id||lead.lead_id,signal_hash:$json.signal_hash||lead.lead_id,
 provider:$json.provider||'QA_PLACES_MOCK',model:$json.model||'gemma-4-e4b',qualification_hypothesis:$json.analysis?.hypothesis||'pending_verification',
 draft:$json.analysis?.draft||lead.example_message,evidence_payload:{analysis:$json.analysis||null,kb_instructions:lead.instructions||null}};
return {json:{lead_id:lead.lead_id,request:req}};""")
    http("Save Research & Draft", "../leads/{{ $json.lead_id }}/research-evidence/service", "POST", "={{ JSON.stringify($json.request) }}")
    http("Reply Gate", "conversation-check", "POST", "={{ JSON.stringify({lead_id:$json.lead_id,inbound_text:$json.inbound_text||''}) }}")
    branch("Opportunity Detected?", "={{ $json.notify_owner === true }}")
    http("Request EVA Owner Alert", "owner-notification", "POST", "={{ JSON.stringify({lead_id:$json.lead_id,intent:$json.intent}) }}")
    branch("Is Prepared Reply?", "={{ $json.action === 'PREPARE_REPLY' }}")
    code("Prepare Reply Draft", r"""const gate=$input.item.json;
const ctx=$('Split Active Conversations').item.json;
const first=(ctx.full_name||'').split(/\s+/)[0]||'equipo';
const company=ctx.company||'vuestra empresa';
const draft='Hola '+first+', gracias por tu respuesta. ¿Qué prioridad tiene hoy la gestión tecnológica en '+company+'?';
return {json:{lead_id:ctx.lead_id,intent:gate.intent||'GENERAL',draft_message:draft}};""")
    http("Save Reply Draft", "save-conversation-draft", "POST",
         "={{ JSON.stringify({lead_id:$json.lead_id,draft_message:$json.draft_message,intent:$json.intent}) }}")

    def chain(*names):
        for left, right in zip(names, names[1:]):
            links[left] = {"main": [[{"node": right, "type": "main", "index": 0}]]}

    links["Schedule 09-11 & 15-18 Madrid"] = {"main": [[{"node": "Get Enrichment Queue", "type": "main", "index": 0},
                                                      {"node": "Get Active Conversations", "type": "main", "index": 0}]]}
    chain("Get Enrichment Queue", "Split New Acceptances", "Merge Queues")
    chain("Get Active Conversations", "Split Active Conversations")
    links["Split Active Conversations"] = {"main": [[{"node": "Merge Queues", "type": "main", "index": 1}]]}
    links["Merge Queues"] = {"main": [[{"node": "Is New Acceptance?", "type": "main", "index": 0}]]}
    links["Is New Acceptance?"] = {"main": [[{"node": "Enrich with Places", "type": "main", "index": 0}],
                                            [{"node": "Reply Gate", "type": "main", "index": 0}]]}
    chain("Enrich with Places", "Enrich with PageSpeed", "Combine Research Evidence", "Analyze Evidence with CT630", "Build Research & Draft Request", "Save Research & Draft")
    links["Reply Gate"] = {"main": [[{"node": "Opportunity Detected?", "type": "main", "index": 0}]]}
    links["Opportunity Detected?"] = {"main": [[{"node": "Request EVA Owner Alert", "type": "main", "index": 0}],
                                               [{"node": "Is Prepared Reply?", "type": "main", "index": 0}]]}
    links["Request EVA Owner Alert"] = {"main": [[{"node": "Is Prepared Reply?", "type": "main", "index": 0}]]}
    links["Is Prepared Reply?"] = {"main": [[{"node": "Prepare Reply Draft", "type": "main", "index": 0}]]}
    chain("Prepare Reply Draft", "Save Reply Draft")
    return {"name": "2. Lead Enrichment & Conversation (QA)", "nodes": nodes, "connections": links,
            "settings": {"timezone": "Europe/Madrid"}, "active": False}


if __name__ == "__main__":
    import hashlib
    import socket
    if socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("CT637 only")
    raw = json.dumps(build())
    subprocess.run(["python3", "/opt/lss-qa/commercial/apply_research_workflow.py", "--sha256",
                    hashlib.sha256(raw.encode()).hexdigest(), "--lead-enrichment", "--apply"],
                   input=raw, text=True, check=True)
