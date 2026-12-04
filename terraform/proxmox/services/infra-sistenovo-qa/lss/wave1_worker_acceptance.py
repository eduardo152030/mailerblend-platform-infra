#!/usr/bin/env python3
"""Run live WRK-01/02/03/04/06 inside the isolated synthetic worker."""
import json
import os
import requests

WORKER = "http://127.0.0.1:3001"
MOCK = "http://mock-providers:8080"
TOKEN = os.environ.get("ENRICHMENT_API_TOKEN", "")


def call(method, path, payload=None, token=None):
    headers = {"X-Enrichment-Token": token} if token else {}
    try:
        response = requests.request(method, WORKER + path, json=payload, headers=headers,
                                    timeout=8, allow_redirects=False)
        return response.status_code, response.json()
    except ValueError:
        return response.status_code, {}


def journal():
    response = requests.get(MOCK + "/v1/journal", timeout=5, allow_redirects=False)
    response.raise_for_status()
    return response.json()["calls"]


def main():
    if (os.environ.get("LSS_PROVIDER_MODE") != "qa" or not TOKEN
            or os.environ.get("LSS_QA_GOOGLE_PLACES_BASE_URL") != "http://mock-providers:8080/v1/google-places"
            or os.environ.get("LSS_QA_PAGESPEED_URL") != "http://mock-providers:8080/v1/pagespeed"):
        raise SystemExit("Refusing worker acceptance outside the synthetic QA identity")
    results = {}
    before = journal()
    status, health = call("GET", "/health")
    assert status == 200 and health["service"] == "signals-worker"

    for token in (None, "wrong-synthetic-token"):
        status, body = call("POST", "/enrich", {"company": "Synthetic"}, token)
        assert status == 401 and body == {"error": "unauthorized"}
    results["WRK-01"] = "PASS"
    results["WRK-02"] = "PASS"
    assert journal() == before, "Unauthenticated requests reached a provider"

    status, enriched = call("POST", "/enrich/places", {
        "company": "Clinica Sintetica Uno", "location": "Madrid", "pack": "GUARDIAN",
    }, TOKEN)
    assert status == 200 and enriched["found"] is True
    assert enriched["place_id"] == "synthetic-place-001"
    assert enriched["data"]["name"] == "Clinica Sintetica Uno"
    after_mock = journal()
    assert after_mock["google_places"] - before["google_places"] == 2
    results["WRK-03"] = "PASS"

    marker = "private-key-must-not-leak"
    status, partial = call("POST", "/enrich", {
        "company": "Clinica Sintetica Uno", "pack": "GUARDIAN",
        "website": f"https://maps.googleapis.com/{marker}",
    }, TOKEN)
    assert status == 200
    assert partial["signals"]["web"] == {
        "reachable": False, "error": "Provider enrichment unavailable",
    }
    assert marker not in json.dumps(partial)
    results["WRK-04"] = "PASS"

    for path in ("/login", "/search/people", "/job/invite", "/job/check-connection"):
        status, _ = call("POST", path, {"company": "Synthetic"}, TOKEN)
        assert status == 404
    after = journal()
    assert after["prohibited_external"] == before["prohibited_external"]
    results["WRK-06"] = "PASS"
    evidence = {
        "schema_version": "lss-wave1-worker-runtime-v1",
        "project": "lss-integrated-qa", "cases": results,
        "external_actions_observed": 0, "secrets_included": False,
    }
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
