"""Production and QA consent profiles stay segregated."""
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.attribution import authority
from app.routers.v1 import offline_manual


def test_production_authority_defaults_dark(monkeypatch):
    monkeypatch.setenv("CRM_ATTRIBUTION_PROFILE", "production")
    monkeypatch.setenv("CRM_ATTRIBUTION_SCOPE", "sistenovo-production")
    monkeypatch.delenv("CRM_ATTRIBUTION_V1_ENABLED", raising=False)
    assert not authority.enabled()
    monkeypatch.setenv("CRM_ATTRIBUTION_V1_ENABLED", "1")
    assert authority.enabled()
    assert authority.supported_origins() == authority.PRODUCTION_ORIGINS
    monkeypatch.setenv("CRM_ATTRIBUTION_SCOPE", "sistenovo-qa")
    assert not authority.enabled()


@pytest.mark.parametrize("provider", ["google", "microsoft"])
def test_shared_snapshot_rejects_granular_or_fixture_permissions(provider):
    now = datetime.now(timezone.utc)
    consent = {key: "granted" for key in ("ad_storage", "analytics_storage", "ad_user_data",
                                        "microsoft_ad_storage")}
    consent["ad_personalization"] = "denied"
    consent.update(updated_at=now.isoformat(), policy_version="sistenovo-consent-v2",
                   provider_permissions={p: "granted" if p in ("google", "microsoft") else "unknown"
                                         for p in authority.PROVIDERS})
    touch = {"gclid": "SYNTHETIC_LAB_IDENTIFIER"} if provider == "google" else {"msclkid": "abcd0123" * 4}
    payload = {"consent": consent, **dict.fromkeys(authority.TOUCHES), "last_paid_touch": touch}
    assert provider in authority.snapshot_purposes(payload, now)
    consent["policy_version"] = "sistenovo-consent-v1"
    assert not authority.snapshot_purposes(payload, now)
    consent["policy_version"] = "sistenovo-consent-v2"
    payload["last_paid_touch"] = {"gclid": "TEST_FIXTURE"}
    assert not authority.snapshot_purposes(payload, now)
    payload["last_paid_touch"] = touch
    consent["provider_permissions"][provider] = "denied"
    assert not authority.snapshot_purposes(payload, now)


@pytest.mark.asyncio
async def test_production_export_cannot_use_qa_or_synthetic_source(monkeypatch):
    for name in ("CRM_OFFLINE_MANUAL_SYNTHETIC", "CRM_OFFLINE_MANUAL_PRODUCTION"):
        monkeypatch.delenv(name, raising=False)
    assert offline_manual.export_profile() is None
    monkeypatch.setenv("CRM_OFFLINE_MANUAL_SYNTHETIC", "1")
    assert offline_manual.evidence_context() == ("sistenovo-qa", "synthetic")
    monkeypatch.setenv("CRM_OFFLINE_MANUAL_PRODUCTION", "1")
    assert offline_manual.export_profile() is None
    monkeypatch.delenv("CRM_OFFLINE_MANUAL_SYNTHETIC")
    assert offline_manual.evidence_context() == ("sistenovo-production", authority.SNAPSHOT_SOURCE)
    monkeypatch.setenv("CRM_OFFLINE_MANUAL_DSN", "must-not-connect")
    monkeypatch.setenv("CRM_OFFLINE_PRODUCTION_DATABASE", "sistenovo_qa")
    with pytest.raises(HTTPException, match="Production database not configured"):
        async with offline_manual.database():
            pytest.fail("A production profile opened the QA database")
