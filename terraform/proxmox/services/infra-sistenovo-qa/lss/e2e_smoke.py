#!/usr/bin/env python3
"""Local hermetic smoke; writes sanitized metrics, never calls external providers."""
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen


def request(url):
    try:
        with urlopen(url, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def main():
    mock = os.environ.get("MOCK_BASE_URL", "http://mock-providers:8080")
    crm = os.environ.get("CRM_API_URL", "http://crm-api:8080")
    if not mock.startswith("http://mock-providers:") or not crm.startswith("http://crm-api:"):
        raise SystemExit("Refusing non-hermetic service URL")
    failures = []
    _, before = request(mock + "/v1/journal")
    before_prohibited = int(before.get("calls", {}).get("prohibited_external", 0))
    for pack in ("GUARDIAN", "MOTOR", "FORTALEZA"):
        status, body = request(f"{mock}/v1/discovery?pack={pack}")
        if status != 200 or body.get("leads", [{}])[0].get("pack") != pack:
            failures.append("discovery:" + pack)
    for path in ("/v1/google-places/textsearch", "/v1/pagespeed", "/v1/calcom/availability"):
        status, _ = request(mock + path)
        if status != 200:
            failures.append("mock:" + path)
    status, body = request(mock + "/v1/linkedin")
    if status != 403 or body.get("action_executed") is not False:
        failures.append("prohibited-linkedin")
    status, _ = request(crm + "/ready")
    if status != 200:
        failures.append("crm-ready")
    _, journal = request(mock + "/v1/journal")
    external_attempts = int(journal.get("calls", {}).get("prohibited_external", 0)) - before_prohibited
    passed = not failures and external_attempts == 1  # the intentional denied probe only
    result = {
        "schema_version": "lss-qa-e2e-result-v1",
        "fixture_version": os.environ.get("FIXTURE_VERSION", "lss-synthetic-v1"),
        "pass": passed,
        "failures": failures,
        "isolation_failures": 0 if passed else 1,
        "unexpected_external_action_attempts": 0 if external_attempts == 1 else external_attempts,
        "last_success_timestamp": int(time.time()) if passed else 0,
        "scope": "hermetic-smoke-only; full acceptance remains pending",
    }
    target = Path(os.environ.get("RESULT_PATH", "/results/latest.json"))
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, sort_keys=True) + "\n")
    temporary.replace(target)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
