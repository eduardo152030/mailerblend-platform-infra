"""Read-only FormEntries lists for web submissions, invoices and activity."""
import json
from typing import Annotated
from uuid import UUID

from asyncpg import Connection
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.db import get_db

router = APIRouter(tags=["form-entries"])


class Page(BaseModel):
    limit: int = Query(50, ge=1, le=200)
    offset: int = Query(0, ge=0)


def page_result(rows, total, page):
    return {"items": [dict(row) for row in rows], "count": len(rows), "total": total,
            "limit": page.limit, "offset": page.offset}


@router.get("/v1/formulario-web")
async def list_submissions(page: Annotated[Page, Query()], conn: Connection = Depends(get_db)):
    rows = await conn.fetch(
        """SELECT id, contacto_id, contacto_nombre, servicio_relacionado, mensaje, origen, submitted_at
           FROM formulario_web ORDER BY submitted_at DESC NULLS LAST, id DESC LIMIT $1 OFFSET $2""",
        page.limit, page.offset,
    )
    return page_result(rows, await conn.fetchval("SELECT count(*) FROM formulario_web"), page)


@router.get("/v1/formulario-web/{submission_id}")
async def submission_detail(submission_id: UUID, conn: Connection = Depends(get_db)):
    submission = await conn.fetchrow(
        """SELECT id, contacto_id, contacto_nombre, servicio_relacionado, como_nos_conociste,
                  tipo_solucion, situacion_infraestructura, problema_fiabilidad,
                  parte_infraestructura, herramientas_conectar, tipo_soporte,
                  mensaje, urgencia, submitted_at
           FROM public.formulario_web WHERE id = $1""",
        submission_id,
    )
    if submission is None:
        raise HTTPException(404, "Form submission not found")
    evaluations = await conn.fetch(
        """SELECT q.formulario_id, q.policy_version, q.score, q.lead_tag, q.prioridad,
                  q.probabilidad, q.next_action, q.breakdown::text AS breakdown, q.calculated_at
           FROM public.webform_qualification q
           JOIN public.formulario_web f ON f.id = q.formulario_id
           WHERE f.id = $1 OR f.contacto_id = $2
           ORDER BY q.calculated_at DESC, q.formulario_id DESC""",
        submission_id, submission["contacto_id"],
    )
    history = [{**row, "breakdown": json.loads(row["breakdown"])} for row in evaluations]
    return {
        "submission": dict(submission),
        "qualification": next((row for row in history if row["formulario_id"] == submission_id), None),
        "latest_contact_qualification": next(iter(history), None) if submission["contacto_id"] else None,
        "evaluations": history if submission["contacto_id"] else [],
    }


@router.get("/v1/facturas")
async def list_invoices(page: Annotated[Page, Query()], conn: Connection = Depends(get_db)):
    rows = await conn.fetch(
        """SELECT id, contacto_id, invoice_number, invoice_value, currency, status, issue_date, due_date
           FROM facturas ORDER BY issue_date DESC NULLS LAST, id DESC LIMIT $1 OFFSET $2""",
        page.limit, page.offset,
    )
    return page_result(rows, await conn.fetchval("SELECT count(*) FROM facturas"), page)


@router.get("/v1/historial")
async def list_activity(page: Annotated[Page, Query()], conn: Connection = Depends(get_db)):
    scope = "WHERE linkedin_lead_id IS NULL AND (contacto_id IS NOT NULL OR oportunidad_id IS NOT NULL)"
    rows = await conn.fetch(
        """SELECT id, contacto_id, oportunidad_id, type, subject, COALESCE(activity_date, created_at) AS occurred_at
           FROM historial """
        + scope + " ORDER BY COALESCE(activity_date, created_at) DESC NULLS LAST, id DESC LIMIT $1 OFFSET $2",
        page.limit, page.offset,
    )
    return page_result(rows, await conn.fetchval("SELECT count(*) FROM historial " + scope), page)
