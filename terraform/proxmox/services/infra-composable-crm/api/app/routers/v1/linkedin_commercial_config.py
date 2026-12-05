from typing import Any

from asyncpg import Connection
from fastapi import APIRouter, Depends, Header, HTTPException

from app.commercial_config import (
    activity_context,
    draft_contract,
    dry_run_migration,
    load_config,
    qualification_contract,
    stable_hash,
    validate_config,
    CommercialConfigurationError,
)
from app.core.crm_access import CRMAccess, require_linkedin_editor
from app.db import get_db

router = APIRouter(prefix="/v1/linkedin-sourcing/commercial-config", tags=["linkedin-commercial-config"])


@router.get("/current")
async def current_commercial_configuration() -> dict[str, Any]:
    config = load_config()
    return {
        **activity_context(config),
        "packs": config["packs"],
        "source": config["source"],
        "historical_provenance": config["historical_provenance"],
    }


@router.get("/qualification-contract")
async def current_qualification_contract() -> dict[str, Any]:
    return qualification_contract(load_config())


@router.get("/draft-contract")
async def current_draft_contract() -> dict[str, Any]:
    return draft_contract(load_config())


@router.post("/dry-run")
async def dry_run_commercial_migration(
    conn: Connection = Depends(get_db),
    _access: CRMAccess = Depends(require_linkedin_editor),
) -> dict[str, Any]:
    config = load_config()
    return {
        **activity_context(config),
        "disposition_inventory": config["source"]["identity_inventory"],
        "migration": await dry_run_migration(conn, config),
    }


@router.post("/validate")
async def validate_candidate_configuration(
    candidate: dict[str, Any],
    base_version: str = Header(..., alias="X-Commercial-Config-Base-Version"),
    base_hash: str = Header(..., alias="X-Commercial-Config-Base-Hash"),
    _access: CRMAccess = Depends(require_linkedin_editor),
) -> dict[str, Any]:
    current = load_config()
    current_hash = stable_hash(current)
    if base_version != current["configuration_version"] or base_hash != current_hash:
        raise HTTPException(409, "Commercial configuration changed; reload before validating")
    try:
        validated = validate_config(candidate)
    except CommercialConfigurationError as error:
        raise HTTPException(422, str(error)) from None
    candidate_hash = stable_hash(validated)
    if validated["configuration_version"] == base_version and candidate_hash != current_hash:
        raise HTTPException(409, "Changed commercial content requires a new configuration_version")
    return {
        "valid": True,
        "base_version": base_version,
        "base_hash": base_hash,
        "candidate_version": validated["configuration_version"],
        "candidate_hash": candidate_hash,
        "write_policy": "VALIDATION_ONLY; submit the candidate through a reviewed Git PR",
    }
