"""Authenticated internal API consumed only through the n8n gateway."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy.exc import SQLAlchemyError

from db import SessionLocal
from .contract import ContractError, normalize, request_hash
from .repository import (
    IdempotencyConflict, RateLimitExceeded, enqueue, get_for_agent, public_view,
)
from .security import AuthError, Settings, authenticate, authenticate_monitoring, secure_equal
from .operations import operational_status, prometheus_text

router = APIRouter(prefix="/internal/agent-notifications/v1", tags=["agent-notifications"])


def error(status: int, code: str, message: str, headers: dict | None = None):
    return JSONResponse(status_code=status, content={"ok": False, "error": code, "detail": message}, headers=headers)


def credentials(request: Request):
    return (
        request.headers.get("X-EVA-Agent-Gateway", ""),
        request.headers.get("X-Agent-Name", ""),
        request.headers.get("Authorization", ""),
    )


async def json_body(request: Request):
    raw_length = request.headers.get("Content-Length")
    if raw_length is not None:
        try:
            length = int(raw_length)
        except (TypeError, ValueError) as exc:
            raise ContractError("invalid Content-Length") from exc
        if length < 0:
            raise ContractError("invalid Content-Length")
        if length > 2_200_000:
            raise ContractError("request body too large")
    body = bytearray()
    try:
        async for chunk in request.stream():
            if len(body) + len(chunk) > 2_200_000:
                raise ContractError("request body too large")
            body.extend(chunk)
    except ContractError:
        raise
    except Exception as exc:
        raise ContractError("could not read request body") from exc
    try:
        import json
        return json.loads(bytes(body))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ContractError("valid JSON required") from exc


@router.post("/notifications")
async def create_notification(request: Request):
    settings = Settings.load()
    gateway, agent, authorization = credentials(request)
    try:
        authenticate(settings, gateway, agent, authorization)
        payload, redactions = normalize(await json_body(request))
        if payload["agent"] != agent:
            return error(403, "agent_mismatch", "agent header and payload differ")
        db = SessionLocal()
        try:
            row, duplicate = enqueue(db, payload, request_hash(payload), redactions, settings.requests_per_minute)
            body = {"ok": True, "duplicate": duplicate, "queued": True, "notification": public_view(row)}
            return JSONResponse(status_code=200 if duplicate else 202, content=body)
        finally:
            db.close()
    except AuthError as exc:
        return error(401, "unauthorized", str(exc))
    except ContractError as exc:
        return error(422, "invalid_contract", str(exc))
    except IdempotencyConflict as exc:
        return error(409, "idempotency_conflict", str(exc))
    except RateLimitExceeded as exc:
        return error(429, "rate_limited", str(exc), {"Retry-After": "60"})
    except RuntimeError:
        return error(503, "not_ready", "agent notification service is not ready")


@router.post("/status")
async def notification_status(request: Request):
    settings = Settings.load()
    gateway, agent, authorization = credentials(request)
    try:
        authenticate(settings, gateway, agent, authorization)
        body = await json_body(request)
        if not isinstance(body, dict) or not isinstance(body.get("notification_id"), str):
            raise ContractError("notification_id is required")
        db = SessionLocal()
        try:
            row = get_for_agent(db, body["notification_id"], agent)
            if row is None:
                return error(404, "not_found", "notification not found")
            return {"ok": True, "notification": public_view(row)}
        finally:
            db.close()
    except AuthError as exc:
        return error(401, "unauthorized", str(exc))
    except ContractError as exc:
        return error(422, "invalid_contract", str(exc))
    except RuntimeError:
        return error(503, "not_ready", "agent notification service is not ready")


@router.get("/health")
async def notification_health(request: Request):
    settings = Settings.load()
    db = SessionLocal()
    try:
        authenticate_monitoring(settings, request.headers.get("Authorization", ""))
        status = operational_status(db, settings)
        return status if status["ok"] else JSONResponse(status_code=503, content=status)
    except AuthError as exc:
        return error(401, "unauthorized", str(exc))
    except (RuntimeError, SQLAlchemyError):
        return error(503, "not_ready", "agent notification service is not ready")
    finally:
        db.close()


@router.get("/metrics")
async def notification_metrics(request: Request):
    settings = Settings.load()
    db = SessionLocal()
    try:
        authenticate_monitoring(settings, request.headers.get("Authorization", ""))
        return PlainTextResponse(prometheus_text(operational_status(db, settings)), media_type="text/plain; version=0.0.4")
    except AuthError as exc:
        return error(401, "unauthorized", str(exc))
    except (RuntimeError, SQLAlchemyError):
        return PlainTextResponse("eva_agent_notifications_ready 0\n", status_code=503)
    finally:
        db.close()
