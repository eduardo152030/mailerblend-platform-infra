"""Validated, Git-versioned Sistenovo commercial context and contracts."""
import hashlib
import json
from pathlib import Path
from typing import Any

from asyncpg import Connection

CONFIG_PATH = Path(__file__).resolve().parent / "commercial/sistenovo-commercial-v1.json"
PACKS = frozenset({"GUARDIAN", "MOTOR", "FORTALEZA"})
REQUIRED_PACK_FIELDS = {
    "proposition", "services", "icp", "roles", "pains", "positive_signals",
    "disqualifiers", "research_depth", "evidence_requirements", "messaging_boundary",
    "conversion_journey",
}


class CommercialConfigurationError(ValueError):
    """Commercial configuration is invalid or not approved for the requested use."""


def stable_hash(data: Any) -> str:
    serialized = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode()).hexdigest()


def validate_config(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict) or data.get("schema_version") != "lss-commercial-config-v1":
        raise CommercialConfigurationError("Unsupported commercial configuration schema")
    if data.get("commercial_identity") != "Sistenovo":
        raise CommercialConfigurationError("New activity must use Sistenovo")
    if not isinstance(data.get("configuration_version"), str) or not data["configuration_version"].startswith("sistenovo-commercial-v"):
        raise CommercialConfigurationError("Invalid commercial configuration version")
    if data.get("status") not in {"PENDING_PO", "APPROVED", "RETIRED"}:
        raise CommercialConfigurationError("Invalid configuration status")
    if not isinstance(data.get("valid_from"), str) or not data["valid_from"].endswith("Z"):
        raise CommercialConfigurationError("valid_from must be an explicit UTC timestamp")
    approval = data.get("approval") or {}
    if approval.get("status") != data["status"]:
        raise CommercialConfigurationError("Approval and configuration status differ")
    if data["status"] == "APPROVED" and not all(approval.get(field) for field in ("approved_by", "approved_at", "reference")):
        raise CommercialConfigurationError("Approved configuration requires actor, timestamp and reference")
    if data["status"] != "APPROVED" and data.get("approved_claims"):
        raise CommercialConfigurationError("Commercial claims require approved configuration")
    if not isinstance(data.get("approved_claims"), list):
        raise CommercialConfigurationError("approved_claims must be a list")
    provenance = data.get("historical_provenance") or {}
    if provenance.get("preserve") is not True or provenance.get("rewrite") is not False:
        raise CommercialConfigurationError("Historical provenance must be preserved without rewrite")
    qualification = data.get("qualification") or {}
    if qualification.get("status") != "PENDING_PO":
        raise CommercialConfigurationError("Qualification activation requires separate approval")
    if qualification.get("scoring_weights") is not None or qualification.get("qualification_thresholds") is not None:
        raise CommercialConfigurationError("Weights and thresholds require explicit PO decisions")
    if qualification.get("missing_evidence") != "UNKNOWN" or qualification.get("insufficient_evidence") != "PENDING_CONFIGURATION":
        raise CommercialConfigurationError("Insufficient evidence must remain explicit")
    packs = data.get("packs")
    if not isinstance(packs, dict) or set(packs) != PACKS:
        raise CommercialConfigurationError("Exactly GUARDIAN, MOTOR and FORTALEZA are required")
    for code, pack in packs.items():
        if not isinstance(pack, dict) or set(pack) != REQUIRED_PACK_FIELDS:
            raise CommercialConfigurationError(f"Incomplete pack definition: {code}")
        if pack["services"].get("status") != "PENDING_PO":
            raise CommercialConfigurationError(f"Pack services require PO reconciliation: {code}")
        for field in REQUIRED_PACK_FIELDS - {"services", "icp"}:
            value = pack[field]
            if not value or not isinstance(value, (str, list)):
                raise CommercialConfigurationError(f"Invalid {field} for {code}")
    return data


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    return validate_config(json.loads(path.read_text()))


def activity_context(config: dict[str, Any]) -> dict[str, Any]:
    return {
        "commercial_identity": config["commercial_identity"],
        "commercial_configuration_version": config["configuration_version"],
        "commercial_configuration_status": config["status"],
        "configuration_hash": stable_hash(config),
        "effective": config["status"] == "APPROVED",
        "qualification_status": "PENDING_CONFIGURATION",
        "approved_claims": list(config["approved_claims"]),
        "historical_rewrite": False,
    }


def qualification_contract(config: dict[str, Any]) -> dict[str, Any]:
    return {
        "contract_version": "lss-qualification-v1",
        "commercial_configuration_version": config["configuration_version"],
        "input": {
            "evidence": "object with source, observed_at, fields and freshness",
            "pack_candidate": "GUARDIAN | MOTOR | FORTALEZA | null",
        },
        "result": {
            "status": "PENDING_CONFIGURATION",
            "score": None,
            "pack_candidate": None,
            "rationale": ["Commercial scoring and qualification thresholds are pending PO approval"],
            "missing_evidence": "UNKNOWN",
            "configuration_version": config["configuration_version"],
        },
    }


def draft_contract(config: dict[str, Any]) -> dict[str, Any]:
    return {
        "contract_version": "lss-commercial-draft-v1",
        "commercial_identity": config["commercial_identity"],
        "commercial_configuration_version": config["configuration_version"],
        "required": ["lead_id", "draft_message", "ai_rationale", "evidence", "action_type"],
        "approved_claims": list(config["approved_claims"]),
        "action_state": "PENDING_REVIEW",
        "approval": "authenticated human bound to exact content digest",
        "delivery": "MANUAL_ONLY; approval is not delivery",
    }


async def dry_run_migration(conn: Connection, config: dict[str, Any]) -> dict[str, Any]:
    total = await conn.fetchval("SELECT count(*) FROM linkedin_leads")
    legacy = await conn.fetchval(
        "SELECT count(*) FROM linkedin_leads WHERE translate(lower(COALESCE(full_name,'')), 'áéíóúüñ', 'aeiouun') ILIKE '%nucleo%' OR translate(lower(COALESCE(company,'')), 'áéíóúüñ', 'aeiouun') ILIKE '%nucleo%'"
    )
    report = {
        "report_version": "lss-commercial-dry-run-v1",
        "commercial_configuration_version": config["configuration_version"],
        "lead_records": total,
        "legacy_identity_candidates_for_review": legacy,
        "would_update": 0,
        "historical_rewrite": False,
        "rollback": "NO_APPLY; configuration file remains at the previous reviewed revision",
    }
    return {**report, "report_hash": stable_hash(report)}
