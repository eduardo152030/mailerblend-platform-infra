"""Validated, Git-versioned Sistenovo commercial context and contracts."""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
import re
from typing import Any

from asyncpg import Connection

CONFIG_PATH = Path(__file__).resolve().parent / "commercial/sistenovo-commercial-v1.json"
PACKS = frozenset({"GUARDIAN", "MOTOR", "FORTALEZA"})
REQUIRED_PACK_FIELDS = {
    "proposition", "services", "icp", "roles", "pains", "positive_signals",
    "disqualifiers", "research_depth", "evidence_requirements", "messaging_boundary",
    "conversion_journey",
}
TOP_LEVEL_FIELDS = {"schema_version", "commercial_identity", "configuration_version", "status",
                    "valid_from", "source", "approval", "approved_claims", "qualification",
                    "historical_provenance", "packs"}


class CommercialConfigurationError(ValueError):
    """Commercial configuration is invalid or not approved for the requested use."""


def stable_hash(data: Any) -> str:
    serialized = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode()).hexdigest()


def utc_timestamp(value, field):
    if not isinstance(value, str):
        raise CommercialConfigurationError(f"{field} must be an explicit UTC timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise CommercialConfigurationError(f"{field} must be an explicit UTC timestamp") from None
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise CommercialConfigurationError(f"{field} must be an explicit UTC timestamp")


def string_list(value, field):
    if not isinstance(value, list) or not value or any(not isinstance(item, str) or not item.strip() for item in value):
        raise CommercialConfigurationError(f"{field} must be a non-empty list of strings")


def exact_record(value, fields, field):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise CommercialConfigurationError(f"Invalid {field} object")
    return value


def validate_config(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict) or set(data) != TOP_LEVEL_FIELDS or data.get("schema_version") != "lss-commercial-config-v1":
        raise CommercialConfigurationError("Unsupported commercial configuration schema")
    if data.get("commercial_identity") != "Sistenovo":
        raise CommercialConfigurationError("New activity must use Sistenovo")
    if not isinstance(data.get("configuration_version"), str) or not re.fullmatch(r"sistenovo-commercial-v[1-9][0-9]*", data["configuration_version"]):
        raise CommercialConfigurationError("Invalid commercial configuration version")
    status = data.get("status")
    if not isinstance(status, str) or status not in {"PENDING_PO", "APPROVED", "RETIRED"}:
        raise CommercialConfigurationError("Invalid configuration status")
    utc_timestamp(data.get("valid_from"), "valid_from")
    source = exact_record(data.get("source"), {"identity_adr", "pack_adr", "identity_inventory"}, "source")
    for field in source:
        if not isinstance(source[field], str) or not source[field]:
            raise CommercialConfigurationError(f"Invalid source.{field}")
    approval = exact_record(data.get("approval"), {"status", "approved_by", "approved_at", "reference"}, "approval")
    if approval.get("status") != data["status"]:
        raise CommercialConfigurationError("Approval and configuration status differ")
    if data["status"] == "APPROVED":
        if not all(isinstance(approval.get(field), str) and approval[field] for field in ("approved_by", "approved_at", "reference")):
            raise CommercialConfigurationError("Approved configuration requires actor, timestamp and reference")
        utc_timestamp(approval["approved_at"], "approval.approved_at")
    elif any(approval[field] is not None for field in ("approved_by", "approved_at", "reference")):
        raise CommercialConfigurationError("Unapproved configuration must not contain approval metadata")
    if data["status"] != "APPROVED" and data.get("approved_claims"):
        raise CommercialConfigurationError("Commercial claims require approved configuration")
    if not isinstance(data.get("approved_claims"), list) or any(not isinstance(claim, str) or not claim.strip() for claim in data["approved_claims"]):
        raise CommercialConfigurationError("approved_claims must be a list of non-empty strings")
    provenance = exact_record(data.get("historical_provenance"), {"identity", "preserve", "rewrite"}, "historical_provenance")
    if not isinstance(provenance["identity"], str) or not provenance["identity"]:
        raise CommercialConfigurationError("Historical identity is required")
    if provenance.get("preserve") is not True or provenance.get("rewrite") is not False:
        raise CommercialConfigurationError("Historical provenance must be preserved without rewrite")
    qualification = exact_record(data.get("qualification"), {"status", "scoring_weights", "qualification_thresholds", "missing_evidence", "insufficient_evidence"}, "qualification")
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
        services = exact_record(pack["services"], {"included", "excluded", "status"}, f"{code}.services")
        if services["status"] != "PENDING_PO" or services["included"] is not None or services["excluded"] is not None:
            raise CommercialConfigurationError(f"Pack services require PO reconciliation: {code}")
        icp = exact_record(pack["icp"], {"industries", "geographies", "size_thresholds"}, f"{code}.icp")
        string_list(icp["industries"], f"{code}.icp.industries")
        if icp["geographies"] is not None or icp["size_thresholds"] is not None:
            raise CommercialConfigurationError(f"ICP geographies/size thresholds require PO approval: {code}")
        for field in ("roles", "pains", "positive_signals", "disqualifiers", "evidence_requirements", "conversion_journey"):
            string_list(pack[field], f"{code}.{field}")
        if not isinstance(pack["proposition"], str) or not pack["proposition"].strip():
            raise CommercialConfigurationError(f"Invalid proposition for {code}")
        if not isinstance(pack["messaging_boundary"], str) or not pack["messaging_boundary"].strip():
            raise CommercialConfigurationError(f"Invalid messaging_boundary for {code}")
        string_list(pack["research_depth"], f"{code}.research_depth")
        if any(depth not in {"BASIC", "MEDIUM", "DEEP"} for depth in pack["research_depth"]):
            raise CommercialConfigurationError(f"Invalid research_depth for {code}")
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
    counts = await conn.fetchrow(
        "SELECT count(*) AS lead_records, "
        "count(*) FILTER (WHERE translate(lower(COALESCE(full_name,'')), 'áéíóúüñ', 'aeiouun') ILIKE '%nucleo%' "
        "OR translate(lower(COALESCE(company,'')), 'áéíóúüñ', 'aeiouun') ILIKE '%nucleo%') AS legacy_candidates "
        "FROM linkedin_leads"
    )
    report = {
        "report_version": "lss-commercial-dry-run-v1",
        "commercial_configuration_version": config["configuration_version"],
        "commercial_configuration_hash": stable_hash(config),
        "legacy_identity_heuristic": "accent-insensitive text candidate; not proof of identity",
        "lead_records": counts["lead_records"],
        "legacy_identity_candidates_for_review": counts["legacy_candidates"],
        "would_update": 0,
        "historical_rewrite": False,
        "rollback": "NO_APPLY; configuration file remains at the previous reviewed revision",
    }
    return {**report, "report_hash": stable_hash(report)}
