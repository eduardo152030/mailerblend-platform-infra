#!/usr/bin/env python3
"""Render the inactive integrated-QA import candidate to stdout."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

TEMPLATE = Path(__file__).with_name("commercial-discovery-crm-mock-qa.json")
ROUTE = "/v1/linkedin-sourcing/leads/import/service"


def candidate():
    workflow = json.loads(TEMPLATE.read_text())
    nodes = {node["name"]: node for node in workflow["nodes"]}
    request = nodes["Send CRM Import"]
    mapper = nodes["Map CRM Lead Import"]
    validator = nodes["Validate CRM Import Receipt"]["parameters"]
    marker = "company: lead.company.trim(),"
    if mapper["parameters"]["jsCode"].count(marker) != 1:
        raise ValueError("Unexpected CRM lead mapper shape")
    mapper["parameters"]["jsCode"] = mapper["parameters"]["jsCode"].replace(
        marker, marker + "\n      pack_candidate: lead.pack,",
    )
    body_read = "body = JSON.parse(response.body);"
    if validator["jsCode"].count(body_read) != 1:
        raise ValueError("Unexpected CRM receipt parser shape")
    validator["jsCode"] = validator["jsCode"].replace(
        body_read, "body = JSON.parse(typeof response.body === 'string' ? response.body : response.data);",
    )
    if (workflow["active"] is not False or request["parameters"]["url"] != "http://crm-import-mock:8080" + ROUTE
            or any("credentials" in node for node in workflow["nodes"])
            or validator["jsCode"].count("mode: 'MOCK'") != 1):
        raise ValueError("Unexpected mock workflow shape")
    workflow["id"] = "LssCrmImportQa1"
    workflow["name"] = "LSS — Commercial Discovery and CRM Import — Integrated QA"
    request["parameters"]["url"] = "http://crm-api:8080" + ROUTE
    validator["jsCode"] = validator["jsCode"].replace("mode: 'MOCK'", "mode: 'INTEGRATED_QA'")
    return workflow


def queued_candidate():
    workflow = candidate()
    workflow["id"] = "LssCrmQueuedQa1"
    workflow["name"] += " — Queued Inference"
    workflow["settings"]["executionTimeout"] = 2300
    nodes = {node["name"]: node for node in workflow["nodes"]}
    submit = nodes["Analyze Evidence with CT630"]
    submit["parameters"]["options"]["timeout"] = 12000
    submit["parameters"]["jsonBody"] = (
        '={{ JSON.stringify({ operation: "submit", job_id: "lss-" + $execution.id, '
        'input: { fixture: $json.lead.id, evidence: { id: "places-001", ...$json.research } } }) }}'
    )
    status = deepcopy(submit)
    status.update(id="49f7b105-f83e-4e8d-a397-aa636eca3c6b", name="Get Inference Job")
    status["parameters"]["jsonBody"] = (
        '={{ JSON.stringify({ operation: "status", job_id: "lss-" + $execution.id }) }}'
    )

    def node(name, identifier, kind, version, position, parameters):
        return {"name": name, "id": identifier, "type": "n8n-nodes-base." + kind,
                "typeVersion": version, "position": position, "parameters": parameters}

    workflow["nodes"].extend([
        status,
        node("Check Inference Job", "1a40b8f4-c225-4d01-ae53-72404923d1a3", "code", 2, [1800, 360],
             {"jsCode": """const job = $input.first().json;
if (job.job_id !== 'lss-' + $execution.id ||
    !['pending','active','completed'].includes(job.phase) ||
    ($runIndex >= 219 && job.phase !== 'completed')) {
  throw new Error('LSS inference job failed or exceeded its wait budget');
}
return [{json: job}];"""}),
        node("Inference Job Completed", "0e436dd1-2be2-4232-8639-c7a999d98cc7", "if", 2.2, [2040, 360],
             {"conditions": {"options": {"version": 2, "typeValidation": "strict"},
                             "conditions": [{"leftValue": "={{ $json.phase }}", "rightValue": "completed",
                                             "operator": {"type": "string", "operation": "equals"}}],
                             "combinator": "and"}}),
        node("Wait for Inference Job", "a6e9700a-c85d-4c44-9862-cc69329a5ffe", "wait", 1.1, [2280, 520],
             {"resume": "timeInterval", "amount": 10, "unit": "seconds"}),
        node("Read Inference Receipt", "993b0560-cccc-45ac-a063-ddaa51571dd0", "code", 2, [2280, 240],
             {"jsCode": "return [{json: $input.first().json.result}];"}),
    ])
    status["position"] = [1560, 360]
    links = workflow["connections"]
    for source, targets in {
        submit["name"]: ["Check Inference Job"],
        status["name"]: ["Check Inference Job"],
        "Check Inference Job": ["Inference Job Completed"],
        "Inference Job Completed": ["Read Inference Receipt", "Wait for Inference Job"],
        "Wait for Inference Job": [status["name"]],
        "Read Inference Receipt": ["Validate CT630 Analysis"],
    }.items():
        links[source] = {"main": [[{"node": target, "type": "main", "index": 0}] for target in targets]}
    validator = nodes["Validate CT630 Analysis"]["parameters"]
    validator["jsCode"] = validator["jsCode"].replace(
        "result.model !== 'gemma-4-26b'", "typeof result.model !== 'string' || !result.model",
    )
    return workflow


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queued", action="store_true")
    args = parser.parse_args()
    print(json.dumps(queued_candidate() if args.queued else candidate(), indent=2, ensure_ascii=False))
