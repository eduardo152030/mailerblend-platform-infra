"""
Router: LinkedIn Rate Limits
Configuración de límites globales editables desde UI
"""
from datetime import datetime, time, timedelta, timezone
from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Optional, Dict, Any
from uuid import UUID
from zoneinfo import ZoneInfo
from asyncpg import Connection
from pydantic import BaseModel

from app.db import get_db

MADRID_TZ = ZoneInfo("Europe/Madrid")


def madrid_day_bounds_utc(now: datetime | None = None) -> tuple[datetime, datetime]:
    """Inicio y fin [start, end) del día civil en Europe/Madrid expresados en UTC."""
    current = now or datetime.now(MADRID_TZ)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    local_now = current.astimezone(MADRID_TZ)
    start = datetime.combine(local_now.date(), time.min, tzinfo=MADRID_TZ)
    return start.astimezone(timezone.utc), (start + timedelta(days=1)).astimezone(timezone.utc)


def invitation_window(day_start: datetime):
    local = day_start.astimezone(MADRID_TZ)
    monday = local - timedelta(days=local.weekday())
    return (monday.astimezone(timezone.utc),
            (monday + timedelta(days=7)).astimezone(timezone.utc), local.weekday() < 5)


def invitation_budget(sent, weekly, configured, weekday, cooldown):
    cap = min(10, max(0, configured))
    remaining = max(0, min(cap - sent, 50 - weekly)) if weekday and not cooldown else 0
    return dict(sent_today=sent, cap=cap, sent_week=weekly, weekly_cap=50,
                weekday=weekday, remaining=remaining, can_send=remaining > 0)


router = APIRouter(
    prefix="/v1/linkedin-sourcing/rate-limits",
    tags=["LinkedIn Rate Limits"]
)


class RateLimitWrite(BaseModel):
    description: str | None = None
    limit_value: int | None = None
    is_active: bool | None = None


@router.get("")
async def list_rate_limits(
    is_active: bool = Query(True),
    conn: Connection = Depends(get_db)
) -> Dict[str, Any]:
    """Listar todos los rate limits."""
    rows = await conn.fetch(
        """
        SELECT *
        FROM linkedin_rate_limits
        WHERE is_active = $1
        ORDER BY limit_type
        """,
        is_active
    )
    
    return {
        "items": [dict(r) for r in rows],
        "count": len(rows)
    }


@router.get("/{limit_type}")
async def get_rate_limit(
    limit_type: str,
    conn: Connection = Depends(get_db)
) -> Dict[str, Any]:
    """Obtener un rate limit específico."""
    row = await conn.fetchrow(
        "SELECT * FROM linkedin_rate_limits WHERE limit_type = $1",
        limit_type
    )
    
    if not row:
        raise HTTPException(404, f"Rate limit '{limit_type}' not found")
    
    return dict(row)


@router.patch("/{limit_type}")
async def update_rate_limit(
    limit_type: str,
    data: RateLimitWrite,
    conn: Connection = Depends(get_db)
) -> Dict[str, Any]:
    """
    Actualizar valor de un rate limit.
    
    Payload: {"limit_value": 25, "description": "..."}
    """
    payload = data.model_dump(exclude_unset=True)
    exists = await conn.fetchval(
        "SELECT id FROM linkedin_rate_limits WHERE limit_type = $1",
        limit_type
    )
    if not exists:
        raise HTTPException(404, f"Rate limit '{limit_type}' not found")
    
    updates = []
    args = []
    i = 1
    
    if "limit_value" in payload:
        value = int(payload["limit_value"])
        if value < 0:
            raise HTTPException(400, "limit_value must be non-negative")
        if limit_type == "DAILY_INVITES_GLOBAL" and value > 10:
            raise HTTPException(422, "DAILY_INVITES_GLOBAL cannot exceed the internal cap of 10")
        updates.append(f"limit_value = ${i}")
        args.append(value)
        i += 1
    
    if "description" in payload:
        updates.append(f"description = ${i}")
        args.append(payload["description"])
        i += 1
    
    if "is_active" in payload:
        updates.append(f"is_active = ${i}")
        args.append(payload["is_active"])
        i += 1
    
    if not updates:
        raise HTTPException(400, "No fields to update")
    
    updates.append("updated_at = NOW()")
    args.append(limit_type)
    
    await conn.execute(
        f"UPDATE linkedin_rate_limits SET {', '.join(updates)} WHERE limit_type = ${i}",
        *args
    )
    
    return {"limit_type": limit_type, "updated": True}


@router.get("/current/status")
async def get_current_status(
    conn: Connection = Depends(get_db)
) -> Dict[str, Any]:
    """
    Estado actual del rate limiting HOY.
    
    Retorna:
    - Invites enviadas hoy
    - Mensajes enviados hoy
    - Cap global de invites
    - Cap global de mensajes
    - ¿Puede enviar más?
    """
    # Obtener caps globales
    # Límite comercial interno: 10 solicitudes/día en total entre GUARDIAN, MOTOR y FORTALEZA.
    # No es un límite oficial de LinkedIn ni una autorización para automatizar su plataforma.
    daily_invites_cap = await conn.fetchval(
        """
        SELECT limit_value FROM linkedin_rate_limits
        WHERE limit_type = 'DAILY_INVITES_GLOBAL' AND is_active = TRUE
        """
    )
    if daily_invites_cap is None:
        daily_invites_cap = 10
    
    daily_messages_cap = await conn.fetchval(
        """
        SELECT limit_value FROM linkedin_rate_limits
        WHERE limit_type = 'DAILY_MESSAGES_GLOBAL' AND is_active = TRUE
        """
    ) or 50
    
    # Contar actividad del día civil Europe/Madrid (independiente de la TZ de sesión UTC).
    # Incluye tanto el registro legado como los envíos declarados desde el CRM (USER_REPORTED_SENT).
    day_start, day_end = madrid_day_bounds_utc()
    daily_activity_sql = """
        SELECT (
            (SELECT COUNT(*) FROM linkedin_activity_log
             WHERE activity_type = $1 AND executed_at >= $2 AND executed_at < $3)
          + (SELECT COUNT(*) FROM linkedin_action_events e
             JOIN linkedin_approvals p ON p.id = e.approval_id
             WHERE e.event_type = 'USER_REPORTED_SENT' AND p.action_type = $1
               AND e.occurred_at >= $2 AND e.occurred_at < $3
               AND NOT EXISTS (SELECT 1 FROM linkedin_action_events c WHERE c.supersedes_event_id = e.id))
        )::int
    """
    invites_today = await conn.fetchval(daily_activity_sql, "INVITE", day_start, day_end) or 0
    week_start, week_end, weekday = invitation_window(day_start)
    invites_week = await conn.fetchval(daily_activity_sql, "INVITE", week_start, week_end) or 0
    messages_today = await conn.fetchval(daily_activity_sql, "MESSAGE", day_start, day_end) or 0
    
    # ¿Hay cooldown activo?
    cooldown_active = await conn.fetchval(
        """
        SELECT EXISTS(
            SELECT 1 FROM linkedin_cooldowns
            WHERE is_active = TRUE AND cooldown_end > NOW()
        )
        """
    )
    
    return {
        "invites": invitation_budget(invites_today, invites_week, daily_invites_cap,
                                     weekday, cooldown_active),
        "messages": {
            "sent_today": messages_today,
            "cap": daily_messages_cap,
            "remaining": max(0, daily_messages_cap - messages_today),
            "can_send": messages_today < daily_messages_cap and not cooldown_active
        },
        "cooldown_active": bool(cooldown_active)
    }