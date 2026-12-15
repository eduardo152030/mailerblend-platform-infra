"""Evolve the #428 graph in place, using #419 for provider contracts and validation."""
from copy import deepcopy
import fcntl
import json
from pathlib import Path
import socket
import sys

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import apply_research_workflow as qa

ROOT = Path(__file__).resolve().parents[1] / "workflows"
BASE = "http://crm-api:8080/v1/linkedin-sourcing/service/"


def build(profile=qa.QA_E4B, packs="GUARDIAN,MOTOR,FORTALEZA"):
    w = json.loads((ROOT / "replica-3packs.json").read_text())
    research = json.loads((ROOT / "commercial-discovery-research.json").read_text())
    r = qa.render(research, profile, packs)["nodes"]
    nodes = w["nodes"]
    links = w["connections"] = {}

    def code(i, js):
        nodes[i].update(type="n8n-nodes-base.code", typeVersion=2, parameters={"jsCode": js})
        nodes[i].pop("credentials", None)

    def request(i, path):
        params = dict(authentication="genericCredentialType", genericAuthType="httpHeaderAuth",
                      url=path, options={"timeout": 15000, "redirect": {"redirect": {"followRedirects": False}}})
        nodes[i].update(parameters=params, credentials=r[10]["credentials"].copy())

    def chain(*ids):
        for left, right in zip(ids, ids[1:]):
            output = [{"node": nodes[right]["name"], "type": "main", "index": 0}]
            links[nodes[left]["name"]] = {"main": [[], output] if left == 7 else [output]}

    for i, j in [(3, 1), (7, 2), (37, 4), (18, 10), (20, 11)]:
        old = nodes[i]
        nodes[i] = dict(r[j], **{k: old[k] for k in ("name", "position", "id")})
    for j, x, y in [(3, 960, -128), (5, 1200, -160), (6, 1400, -160), (7, 1600, -160),
                    (8, 1800, -160), (9, 1400, 0), (12, 1940, 64), (13, 2120, 64), (14, 2300, 64)]:
        nodes.append(dict(r[j], position=[x, y]))
    request(5, BASE + "limits")
    code(38, """const x=$input.first().json;
if (!Number.isInteger(x.invites?.remaining) || x.invites.cap !== 10) throw Error('CRM shared 10/day invite cap required');
return [{json:{remaining:x.invites.remaining,daily_cap:x.invites.cap,manual_only:true}}];""")
    code(9, "return $input.all();")
    request(10, "=" + BASE + "context/{{ $json.pack }}")
    code(12, """const {query,pack,title,pilot}=$input.first().json;
if (typeof pilot!=='boolean' || !query?.trim() || !title || pack!==$('Loop Packs').first(1,$runIndex).json.pack)
 throw Error('Invalid KB context');
return [{json:{pack,query,title,pilot}}];""")
    for i in [36,14,15]:
        code(i, "return $input.all();")
    request(42, "=" + BASE + "people/{{ $json.pack }}")
    nodes[42]["parameters"].update(sendQuery=True, queryParameters={"parameters": [
        {"name": "query", "value": "={{ $json.query }}"}]})
    code(37, """const person=$input.first().json;
const ctx=$('Loop Queries').first(0,$runIndex).json;
if (person.source!=='SYNTHETIC' || person.pack!==ctx.pack || person.query!==ctx.query ||
    !person.full_name?.trim() || !person.company?.trim() || !person.id ||
    person.linkedin_url!=='https://www.linkedin.com/in/lss-research-synthetic-'+ctx.pack.toLowerCase())
  throw Error('Missing verified QA person');
return [{json:{lead:{...person,crm_id:person.id,id:'synthetic-'+ctx.pack.toLowerCase()}}}];""")
    code(47, """const {lead}=$input.first().json;
return [{json:{logical_key:'lss-import-v2.'+$execution.id+'.'+lead.pack,
 request:{auto_classify:false,leads:[{linkedin_url:lead.linkedin_url,full_name:lead.full_name.trim(),
 company:lead.company.trim(),pack_candidate:lead.pack}]}}}];""")
    nodes[20]["parameters"]["jsCode"] = nodes[20]["parameters"]["jsCode"].replace(
        "return [{ json: {", """const {lead}=$('Attach Search Context').first(0,$runIndex).json;
if (item.lead_id!==lead.crm_id) throw Error('CRM identity mismatch');
return [{ json: {lead,""")
    nodes[48]["parameters"]["jsCode"] = nodes[48]["parameters"]["jsCode"].replace(
        "const receipt = $input.first().json;", "const receipt = $('Split Leads').first(0,$runIndex).json;")
    request(33, "=" + BASE + "lead/{{ $json.lead_id }}")
    # Mixed accepted and pending packs have different run indices. Follow item lineage.
    nodes[43]["parameters"]["jsonBody"] = "={{ JSON.stringify({company:$json.company,pack:$json.pack}) }}"
    nodes[44]["parameters"]["jsCode"] = nodes[44]["parameters"]["jsCode"].replace(
        "$('Attach Search Context').first(0, $runIndex)", "$('Attach Search Context').item")
    nodes[48]["parameters"]["jsCode"] = nodes[48]["parameters"]["jsCode"].replace(
        "$('Split Leads').first(0,$runIndex)", "$('Split Leads').item")
    nodes.append({
        "name": "Connection accepted?", "type": "n8n-nodes-base.if", "typeVersion": 2.2,
        "position": [1824, 560], "id": "0cb903b9-7cfa-425c-8e7c-f1972217873a",
        "parameters": {"options": {}, "conditions": {
            "options": {"caseSensitive": True, "typeValidation": "strict", "version": 2},
            "combinator": "and", "conditions": [{
                "id": "79af8c6b-1e1a-437a-ab6e-8907d1b3df7d",
                "leftValue": "={{ $json.research_allowed === true }}", "rightValue": "",
                "operator": {"type": "boolean", "operation": "true", "singleValue": True}}]}}})
    request(21, "=" + BASE + "templates/{{ $('Get Lead Details').item.json.pack }}")
    code(34, """const templates=$input.all();
if (!templates.length) throw Error('No active template');
const safe=templates.find(t=>t.json.template_name.endsWith('_B'));
if(!safe) throw Error('Missing B');
return [safe];""")
    code(35, """const lead=$('Get Lead Details').first(0,$runIndex).json;
if (lead.id!==$('Split Leads').first(0,$runIndex).json.lead_id ||
    lead.pack!==$('Loop Packs').first(1,$runIndex).json.pack) throw Error('Unexpected lead');
const ev=lead.research_allowed ? $('Validate CRM Research Receipt').item.json : null;
if (ev && ev.lead_id!==lead.id) throw Error('Unexpected evidence');
return [{json:{template:$input.first().json.template_name,lead_id:lead.id,
 extra:ev ? '&evidence='+ev.research_evidence_id : ''}}];""")
    request(23, "=" + BASE + "proposal/{{ $json.lead_id }}?template={{ $json.template }}{{ $json.extra }}")
    nodes[23]["parameters"]["method"] = "POST"
    code(24, """const result=$input.first().json;
if (!result.id || !result.action_state) throw Error('Missing proposal receipt');
return [{json:{...result,queued_for_playwright:result.approved===true}}];""")
    for i in [39,40,41]:
        nodes[i]["disabled"] = True
    chain(1,5,38,3,7,9,10,12,36,14,42,37,47,18,20,33,51,43,44,45,46,48,49,50,21,34,35,23,24,15,7)
    links[nodes[51]["name"]]["main"].append([{"node": nodes[21]["name"], "type": "main", "index": 0}])
    # Real names and profile URLs never leave CRM. Missing packs remain empty.
    gate = deepcopy(nodes[51])
    gate.update(name="Synthetic QA?", position=[620, -320], id="aed86722-5467-4e50-8caf-9aeb75438278")
    gate["parameters"]["conditions"]["conditions"][0].update(
        leftValue="={{ $json.pilot === false }}", id="e6306aa2-fef4-4487-ac8f-b0115b38f26a")
    status = deepcopy(nodes[10])
    status.update(name="CRM pilot status", position=[880, -400], id="7beb2ebd-7a82-48bc-809c-08f739ff6fbe", onError="continueRegularOutput")
    nodes.extend([gate, status])
    request(53, "=" + BASE + "people/{{ $json.pack }}")
    nodes[53]["parameters"].update(method="POST", sendQuery=True,
        queryParameters=deepcopy(nodes[42]["parameters"]["queryParameters"]))
    chain(14, 52, 42)
    links[gate["name"]]["main"].append([{"node": status["name"], "type": "main", "index": 0}])
    hybrid = deepcopy(nodes[10])
    hybrid.update(name="Hybrid Discovery", position=[1120, -400], id="b1c3d5e7-9f21-4a6b-8c3d-2e4f6a8b0c1d")
    occupied = deepcopy(gate)
    occupied.update(name="Pilot Slot Occupied?", position=[1040, -400], id="c2d4e6f8-0a32-4b7c-9d4e-3f5a7b9c1d2e")
    cond = deepcopy(occupied["parameters"]["conditions"]["conditions"][0])
    cond.update(leftValue="={{ $json.state !== 'WAITING_FOR_PROFILE' }}", id="f730b3b4-2c94-4e6a-9b8c-5d7e9f1a3b5c")
    occupied["parameters"]["conditions"]["conditions"] = [cond]
    nodes.append(occupied)
    nodes.append(hybrid)
    request(len(nodes) - 1, "=" + BASE + "hybrid-discover/{{ $('Loop Packs').first(1, $runIndex).json.pack }}")
    nodes[-1]["parameters"]["method"] = "POST"
    chain(53, len(nodes) - 2)
    links[occupied["name"]] = {"main": []}
    hybrid["onError"] = "continueRegularOutput"
    links[occupied["name"]]["main"] = [[{"node": hybrid["name"], "type": "main", "index": 0}], [{"node": hybrid["name"], "type": "main", "index": 0}]]
    chain(len(nodes) - 1, 15)
    for i, text in {
        0:"## QA · Tres packs\nFuentes autorizadas → selección y borrador → envío asistido → aceptación → investigación. Piloto CRM o prueba sintética.",
        6:"## Límites CRM\nMáx. 10 solicitudes/día en total entre GUARDIAN, MOTOR y FORTALEZA. Sin investigación antes de aceptar.",
        11:"## Knowledge Base\nCriterios y consulta del pack activo.",
        16:"## Iteración\nContinúa tras guardar la propuesta.",
        17:"## Descubrimiento híbrido\nGoogle Places + Brave Search + web corporativa pública; CRM con consentimiento e importación manual. Wikidata opt-in. Sin scraping de LinkedIn.",
        25:"## Invitación A/B preaprobada\nPolítica PO 14/12/2026: plantilla A/B/C de invitación queda aprobada automáticamente y lista para Playwright.",
        27:"## Cola Playwright\nRunner visible: Abrir perfil → More → Connect → Add a note → Send → verificar Pendiente → actualizar CRM. Máx. 10/día y 50/semana L–V.",
        31:"## Resultado\nBorrador CRM y revisión humana. Sin actividad de contacto."
    }.items():
        nodes[i]["parameters"]["content"] = text
    w["settings"]["timezone"] = "Europe/Madrid"
    return w


if __name__ == "__main__":
    if socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("CT637 only")
    if "--mock" in sys.argv:
        sys.argv.remove("--mock")
        w = build(qa.QA)
        w["nodes"][0]["parameters"]["content"] += "\n**Prueba explícita de IA simulada**"
    else:
        w = build()
    qa.TARGET, qa.NAME = "Lss3Packs416v1", w["name"]
    qa.bind(w)
    with open("/tmp/lss-qa-heavy.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        existing = qa.current()
        if existing is None or existing["nodes"][0]["id"] != w["nodes"][0]["id"]:
            raise SystemExit("Missing replica")
        digest = __import__("hashlib").sha256(json.dumps(existing, sort_keys=True).encode()).hexdigest()
        if len(sys.argv) == 1:
            print("Current", digest)
        elif sys.argv[1:] != ["--apply", digest]:
            raise SystemExit("Editor changed")
        else:
            print(qa.reconcile(w, Path("/opt/lss-qa/backups"), True))
            if qa.current() != w:
                raise SystemExit("Readback mismatch")
