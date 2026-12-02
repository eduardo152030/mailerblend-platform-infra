"""Dark release gates use synthetic inputs and never contact production."""
import pytest
from fastapi import HTTPException

from app.attribution import authority
from app.routers.v1 import offline_manual


def test_production_authority_remains_dark(monkeypatch):
    monkeypatch.setenv("CRM_ATTRIBUTION_PROFILE", "production")
    monkeypatch.setenv("CRM_ATTRIBUTION_SCOPE", "sistenovo-production")
    monkeypatch.setenv("CRM_ATTRIBUTION_V1_ENABLED", "1")
    monkeypatch.setenv("QA_WEB_ORIGIN", "https://qa-web.example.test")
    assert not authority.enabled()


@pytest.mark.asyncio
async def test_production_export_cannot_use_qa_or_synthetic_issuer(monkeypatch):
    for name in ("CRM_OFFLINE_MANUAL_SYNTHETIC", "CRM_OFFLINE_MANUAL_PRODUCTION"):
        monkeypatch.delenv(name, raising=False)
    assert offline_manual.export_profile() is None
    monkeypatch.setenv("CRM_OFFLINE_MANUAL_SYNTHETIC", "1")
    assert offline_manual.evidence_context() == ("sistenovo-qa", "synthetic")
    monkeypatch.setenv("CRM_OFFLINE_MANUAL_PRODUCTION", "1")
    assert offline_manual.export_profile() is None
    monkeypatch.delenv("CRM_OFFLINE_MANUAL_SYNTHETIC")
    monkeypatch.setenv("CRM_OFFLINE_VERIFIED_AUTHORITY", "synthetic")
    with pytest.raises(HTTPException, match="consent authority unavailable"):
        offline_manual.evidence_context()
    monkeypatch.setenv("CRM_OFFLINE_VERIFIED_AUTHORITY", "verified:fixture-demo")
    monkeypatch.setenv("CRM_OFFLINE_MANUAL_DSN", "must-not-connect")
    monkeypatch.setenv("CRM_OFFLINE_PRODUCTION_DATABASE", "sistenovo_qa")
    with pytest.raises(HTTPException, match="Production database not configured"):
        async with offline_manual.database():
            pytest.fail("A production profile opened the QA database")
