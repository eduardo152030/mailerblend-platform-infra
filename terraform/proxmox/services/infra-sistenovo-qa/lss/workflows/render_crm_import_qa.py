#!/usr/bin/env python3
"""Render the inactive integrated-QA import candidate to stdout."""

import json
from pathlib import Path

TEMPLATE = Path(__file__).with_name("commercial-discovery-crm-mock-qa.json")
ROUTE = "/v1/linkedin-sourcing/leads/import/service"


def candidate():
    workflow = json.loads(TEMPLATE.read_text())
    nodes = {node["name"]: node for node in workflow["nodes"]}
    request = nodes["Send CRM Import"]
    validator = nodes["Validate CRM Import Receipt"]["parameters"]
    if (workflow["active"] is not False or request["parameters"]["url"] != "http://crm-import-mock:8080" + ROUTE
            or any("credentials" in node for node in workflow["nodes"])
            or validator["jsCode"].count("mode: 'MOCK'") != 1):
        raise ValueError("Unexpected mock workflow shape")
    workflow["id"] = "LssCrmImportQa1"
    workflow["name"] = "LSS — Commercial Discovery and CRM Import — Integrated QA"
    request["parameters"]["url"] = "http://crm-api:8080" + ROUTE
    validator["jsCode"] = validator["jsCode"].replace("mode: 'MOCK'", "mode: 'INTEGRATED_QA'")
    return workflow


if __name__ == "__main__":
    print(json.dumps(candidate(), indent=2, ensure_ascii=False))
