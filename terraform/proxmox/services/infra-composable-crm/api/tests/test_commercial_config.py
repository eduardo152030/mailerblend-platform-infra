from copy import deepcopy
from uuid import uuid4

import pytest
from fastapi import HTTPException

from test_linkedin_wave1 import cluster, conn, editor, prepare  # noqa: F401
from app.commercial_config import (
    CommercialConfigurationError,
    activity_context,
    draft_contract,
    dry_run_migration,
    load_config,
    qualification_contract,
    stable_hash,
    validate_config,
)
from app.routers.v1.linkedin_commercial_config import (
    current_commercial_configuration,
    dry_run_commercial_migration,
    validate_candidate_configuration,
)


def test_sistenovo_context_is_versioned_without_effective_commercial_activation():
    config = load_config()
    context = activity_context(config)
    assert context["commercial_identity"] == "Sistenovo"
    assert context["commercial_configuration_version"] == "sistenovo-commercial-v1"
    assert context["effective"] is False
    assert context["qualification_status"] == "PENDING_CONFIGURATION"
    assert context["approved_claims"] == []
    assert context["historical_rewrite"] is False
    assert set(config["packs"]) == {"GUARDIAN", "MOTOR", "FORTALEZA"}
    for pack in config["packs"].values():
        assert pack["services"]["status"] == "PENDING_PO"
    assert config["qualification"]["scoring_weights"] is None
    assert config["qualification"]["qualification_thresholds"] is None


def test_configuration_hash_and_historical_reads_are_deterministic():
    first = load_config()
    second = load_config()
    assert stable_hash(first) == stable_hash(second)
    assert first["historical_provenance"]["identity"] == "Nucleotecnológico"
    assert first["historical_provenance"]["rewrite"] is False


@pytest.mark.parametrize("mutation", [
    "identity", "missing_pack", "claim", "weights", "thresholds", "rewrite", "services", "approved_without_actor",
])
def test_validation_rejects_unapproved_or_incomplete_configuration(mutation):
    candidate = deepcopy(load_config())
    if mutation == "identity":
        candidate["commercial_identity"] = "Nucleotecnológico"
    elif mutation == "missing_pack":
        del candidate["packs"]["MOTOR"]
    elif mutation == "claim":
        candidate["approved_claims"] = ["Unapproved current claim"]
    elif mutation == "weights":
        candidate["qualification"]["scoring_weights"] = {"company_fit": 1}
    elif mutation == "thresholds":
        candidate["qualification"]["qualification_thresholds"] = {"qualified": 1}
    elif mutation == "rewrite":
        candidate["historical_provenance"]["rewrite"] = True
    elif mutation == "services":
        candidate["packs"]["GUARDIAN"]["services"]["status"] = "APPROVED"
    elif mutation == "approved_without_actor":
        candidate["status"] = candidate["approval"]["status"] = "APPROVED"
        candidate["approved_claims"] = ["Claim requiring approval"]
    with pytest.raises(CommercialConfigurationError):
        validate_config(candidate)


def test_qualification_and_draft_contracts_keep_pending_and_manual_boundaries():
    config = load_config()
    qualification = qualification_contract(config)
    assert qualification["result"]["status"] == "PENDING_CONFIGURATION"
    assert qualification["result"]["score"] is None
    assert qualification["result"]["pack_candidate"] is None
    assert qualification["result"]["missing_evidence"] == "UNKNOWN"
    draft = draft_contract(config)
    assert draft["approved_claims"] == []
    assert draft["action_state"] == "PENDING_REVIEW"
    assert draft["delivery"] == "MANUAL_ONLY; approval is not delivery"


@pytest.mark.asyncio
async def test_dry_run_is_repeatable_and_preserves_historical_records(conn):
    await prepare(conn)
    first = await conn.fetchval(
        "INSERT INTO linkedin_leads(linkedin_url,full_name,company) VALUES($1,$2,$3) RETURNING id",
        "https://example.test/historical", "Núcleo Histórico", "Núcleo Tecnológico",
    )
    second = await conn.fetchval(
        "INSERT INTO linkedin_leads(linkedin_url,full_name,company) VALUES($1,$2,$3) RETURNING id",
        "https://example.test/sistenovo", "Sistenovo Synthetic", "Sistenovo",
    )
    before = await conn.fetch("SELECT id,full_name,company,created_at FROM linkedin_leads ORDER BY id")
    config = load_config()
    report_one = await dry_run_migration(conn, config)
    report_two = await dry_run_migration(conn, config)
    assert report_one == report_two
    assert report_one["lead_records"] == 2
    assert report_one["legacy_identity_candidates_for_review"] == 1
    assert report_one["would_update"] == 0
    assert report_one["historical_rewrite"] is False
    assert report_one["commercial_configuration_hash"] == stable_hash(config)
    assert report_one["legacy_identity_heuristic"].endswith("not proof of identity")
    after = await conn.fetch("SELECT id,full_name,company,created_at FROM linkedin_leads ORDER BY id")
    assert list(before) == list(after)
    assert {row["id"] for row in after} == {first, second}


@pytest.mark.asyncio
async def test_api_context_dry_run_and_candidate_validation(conn):
    await prepare(conn)
    config = load_config()
    current = await current_commercial_configuration()
    assert current["commercial_identity"] == "Sistenovo"
    assert current["configuration_hash"] == stable_hash(config)
    dry_run = await dry_run_commercial_migration(conn, editor())
    assert dry_run["disposition_inventory"] == "sistenovo-identity-inventory-v1"
    assert dry_run["migration"]["historical_rewrite"] is False
    valid = await validate_candidate_configuration(config, config["configuration_version"], stable_hash(config), editor())
    assert valid["valid"] is True
    assert valid["candidate_hash"] == stable_hash(config)
    with pytest.raises(HTTPException) as stale:
        await validate_candidate_configuration(config, "sistenovo-commercial-v0", stable_hash(config), editor())
    assert stale.value.status_code == 409
    invalid = deepcopy(config)
    invalid["approved_claims"] = ["Unapproved claim"]
    with pytest.raises(HTTPException) as rejected:
        await validate_candidate_configuration(invalid, config["configuration_version"], stable_hash(config), editor())
    assert rejected.value.status_code == 422


def test_commercial_write_validation_requires_editor_and_base_version():
    from app.main import app
    for path in (
        "/v1/linkedin-sourcing/commercial-config/dry-run",
        "/v1/linkedin-sourcing/commercial-config/validate",
    ):
        operation = app.openapi()["paths"][path]["post"]
        assert any(parameter["name"] == "X-Commercial-Config-Base-Version" and parameter["required"]
                   for parameter in operation.get("parameters", [])) == (path.endswith("/validate"))
        assert any(parameter["name"] == "X-Commercial-Config-Base-Hash" and parameter["required"]
                   for parameter in operation.get("parameters", [])) == (path.endswith("/validate"))
        route = next(route for route in app.routes if getattr(route, "path", None) == path and "POST" in route.methods)
        assert any(dep.call.__name__ == "require_linkedin_editor" for dep in route.dependant.dependencies)


def test_http_roles_version_hash_and_nested_validation():
    from fastapi.testclient import TestClient
    from app.core.crm_access import CRMAccess, require_crm_access, require_linkedin_editor
    from app.main import app
    config = load_config()
    headers = {"X-Commercial-Config-Base-Version": config["configuration_version"],
               "X-Commercial-Config-Base-Hash": stable_hash(config)}
    client = TestClient(app)
    viewer = CRMAccess(uuid4(), False, {"linkedin_sourcing": "viewer"}, frozenset())
    app.dependency_overrides[require_crm_access] = lambda: viewer
    app.dependency_overrides[require_linkedin_editor] = lambda: viewer
    try:
        assert client.post("/v1/linkedin-sourcing/commercial-config/validate", json=config,
                           headers=headers).status_code == 403
        access = editor()
        app.dependency_overrides[require_crm_access] = lambda: access
        app.dependency_overrides[require_linkedin_editor] = lambda: access
        assert client.post("/v1/linkedin-sourcing/commercial-config/validate", json=config,
                           headers=headers).status_code == 200
        changed = deepcopy(config)
        changed["packs"]["GUARDIAN"]["services"]["included"] = ["Unapproved service"]
        assert client.post("/v1/linkedin-sourcing/commercial-config/validate", json=changed,
                           headers=headers).status_code == 409
        changed["configuration_version"] = "sistenovo-commercial-v2"
        assert client.post("/v1/linkedin-sourcing/commercial-config/validate", json=changed,
                           headers=headers).status_code == 422
        for mutation in ("services_null", "invalid_timestamp", "extra_field", "invalid_icp"):
            candidate = deepcopy(config)
            if mutation == "services_null":
                candidate["packs"]["GUARDIAN"]["services"] = None
            elif mutation == "invalid_timestamp":
                candidate["valid_from"] = "invalidZ"
            elif mutation == "extra_field":
                candidate["pricing"] = {"EUR": 1}
            else:
                candidate["packs"]["GUARDIAN"]["icp"]["geographies"] = ["Unknown"]
            response = client.post("/v1/linkedin-sourcing/commercial-config/validate",
                                   json=candidate, headers=headers)
            assert response.status_code == 422, (mutation, response.status_code, response.text)
        candidate = deepcopy(config)
        candidate["configuration_version"] = "sistenovo-commercial-v2"
        assert client.post("/v1/linkedin-sourcing/commercial-config/validate", json=candidate,
                           headers=headers).status_code == 200
    finally:
        app.dependency_overrides.clear()
