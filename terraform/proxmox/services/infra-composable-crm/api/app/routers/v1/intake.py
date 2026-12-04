from __future__ import annotations

import json
import os
import secrets
from typing import Any, Dict, Optional
from uuid import UUID, uuid4
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Header
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field, model_validator
from asyncpg import Connection

from app.attribution import authority
from app.attribution.validation import sanitize, scoreable_click
from app.core.lead_catalog import invalid_catalog_field
from app.core.lead_identity import normalize_professional_email, normalize_spanish_phone
from app.db import get_db
from app.db.contact_identity import lock_contact_email, normalize_contact_email
from app.notifications.outbox import enqueue_contact, enqueue_form

class SafeIntakeRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def route(request):
            try:
                return await handler(request)
            except RequestValidationError:
                return JSONResponse(status_code=422, content={"detail": {"code": "INVALID_INTAKE_PAYLOAD"}})

        return route


router = APIRouter(prefix="/v1/intake", tags=["intake"], route_class=SafeIntakeRoute)


# ----------------------------
# Urgencia (Fecha de inicio)
# ----------------------------
URGENCIA_ALLOWED = {
    "Lo antes posible",
    "Durante este mes",
    "En los próximos 2-3 meses",
    "Aún no lo sé",
}

URGENCIA_SCORE = {
    "Lo antes posible": 20,
    "Durante este mes": 15,
    "En los próximos 2-3 meses": 5,
    "Aún no lo sé": 0,
}


def validate_urgencia_value(v: Optional[str]) -> Optional[str]:
    """
    Validación defensiva (sin depender de versión de Pydantic):
    - None/"" -> None
    - si viene valor, debe ser uno de los literales permitidos.
    """
    if v is None:
        return None
    if isinstance(v, str) and v.strip() == "":
        return None
    if v not in URGENCIA_ALLOWED:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "invalid_urgencia",
                "message": f"urgencia inválida: {v}",
                "allowed": sorted(list(URGENCIA_ALLOWED)),
            },
        )
    return v


# ----------------------------
# Security: Ingest Secret
# ----------------------------
def get_ingest_secret(
    x_ingest_secret: Optional[str] = Header(default=None, alias="X-Ingest-Secret"),
) -> bool:
    """
    Protege el endpoint con un shared secret:
      - .env: CRM_INGEST_SECRET=...
      - Header: X-Ingest-Secret: ...
    """
    expected = os.getenv("CRM_INGEST_SECRET")

    # Si no está definido en el servidor, fallamos "cerrado" (secure by default)
    if not expected:
        raise HTTPException(status_code=500, detail="CRM_INGEST_SECRET not configured")

    if not x_ingest_secret:
        raise HTTPException(status_code=401, detail="Missing ingest secret")

    # Constant-time compare
    if not secrets.compare_digest(x_ingest_secret, expected):
        raise HTTPException(status_code=401, detail="Invalid ingest secret")

    return True


# ----------------------------
# Payload (contrato MVP)
# ----------------------------
class UTM(BaseModel):
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    utm_content: Optional[str] = None
    utm_term: Optional[str] = None
    adgroup: Optional[str] = None
    device: Optional[str] = None
    placement: Optional[str] = None
    keyword: Optional[str] = None
    creative: Optional[str] = None
    gclid: Optional[str] = None
    msclkid: Optional[str] = None
    li_fat_id: Optional[str] = None
    fbclid: Optional[str] = None
    ads_platform: Optional[str] = None
    landing_url: Optional[str] = None
    referrer_url: Optional[str] = None
    first_visit_at: Optional[str] = None  # ISO string; DB castea
    # created_at lo deja el server


class WebForm(BaseModel):
    servicio_relacionado: str
    como_nos_conociste: Optional[str] = None
    mensaje: str

    # ✅ NUEVO: urgencia (Fecha de inicio)
    urgencia: Optional[str] = Field(
        default=None,
        description='Fecha de inicio (literal): "Lo antes posible" | "Durante este mes" | "En los próximos 2-3 meses" | "Aún no lo sé"',
    )

    # Campos dinámicos (opcionales)
    tipo_solucion: Optional[str] = None
    situacion_infraestructura: Optional[str] = None
    problema_fiabilidad: Optional[str] = None
    parte_infraestructura: Optional[str] = None
    herramientas_conectar: Optional[str] = None
    tipo_soporte: Optional[str] = None

    # meta opcional
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    origen: Optional[str] = "Formulario web"


class LeadIntakeRequest(BaseModel):
    # Identidad
    nombre: str
    email: str
    telefono: Optional[str] = None
    company_name: Optional[str] = None
    company_size: Optional[str] = None
    cargo: Optional[str] = None
    ciudad: Optional[str] = None
    pais: Optional[str] = None
    tipo_empresa: Optional[str] = None

    # Consentimientos
    gdpr_consent: bool = False
    marketing_consent: bool = False

    # Tracking + Form
    utm: Optional[UTM] = None
    attribution: Any = None

    @model_validator(mode="before")
    @classmethod
    def no_legacy_fallback(cls, data):
        if isinstance(data, dict) and "attribution" in data:
            return {**data, "utm": None}
        return data
    form: WebForm

    # para auditoría
    source: str = Field(default="lambda", description="quien envía el intake: lambda/api/etc")


# ----------------------------
# Triage (MVP, portable)
# ----------------------------
def compute_triage(payload: LeadIntakeRequest, *, verified_click: bool = False) -> Dict[str, Any]:
    """
    Devuelve:
      lead_tag: Cold/Warm/Hot/Qualified/Unqualified
      prioridad: Alta/Media/Baja
      next_action: SEND_EMAIL/CALL/BOOK_MEETING/SEND_PROPOSAL/FOLLOW_UP/NO_ACTION
      probabilidad: 0..100
      score: int
      breakdown: dict
    """
    score = 0
    breakdown: Dict[str, Any] = {}

    # Señales básicas (MVP)
    if payload.gdpr_consent:
        score += 5
        breakdown["gdpr_consent"] = 5

    if payload.company_name:
        score += 5
        breakdown["company_name"] = 5

    if payload.cargo and payload.cargo.lower() in ("owner", "ceo", "founder", "director", "cto"):
        score += 15
        breakdown["decision_maker"] = 15

    # Por servicio (intención)
    srv = (payload.form.servicio_relacionado or "").lower()
    if "cloud" in srv or "devops" in srv or "sre" in srv:
        score += 20
        breakdown["service_intent_high"] = 20
    elif "infraestructura" in srv:
        score += 15
        breakdown["service_intent_mid"] = 15
    elif "automatización" in srv or "integraciones" in srv:
        score += 15
        breakdown["service_intent_mid"] = 15
    elif "outsourcing" in srv or "cau" in srv:
        score += 15
        breakdown["service_intent_mid"] = 15
    elif "desarrollo" in srv:
        score += 10
        breakdown["service_intent_low"] = 10

    # Longitud del mensaje como proxy de dolor
    msg_len = len(payload.form.mensaje or "")
    if msg_len >= 200:
        score += 20
        breakdown["message_detail"] = 20
    elif msg_len >= 80:
        score += 10
        breakdown["message_detail"] = 10

    # Tracking fuerte (click id)
    utm = payload.utm
    has_click_id = False
    if verified_click or (utm and (utm.gclid or utm.msclkid or utm.li_fat_id or utm.fbclid)):
        score += 10
        breakdown["click_id_present"] = 10
        has_click_id = True

    # ✅ Urgencia scoring (tal cual pediste)
    urgencia = payload.form.urgencia
    urg_points = 0
    if urgencia:
        urg_points = URGENCIA_SCORE.get(urgencia, 0)
    score += urg_points
    breakdown["urgencia"] = urg_points

    # Clasificación simple (tu lógica actual)
    if score >= 55:
        lead_tag = "Hot"
        prioridad = "Alta"
        next_action = "BOOK_MEETING"
        probabilidad = 70
    elif score >= 35:
        lead_tag = "Warm"
        prioridad = "Media"
        next_action = "FOLLOW_UP"
        probabilidad = 45
    elif score >= 20:
        lead_tag = "Cold"
        prioridad = "Media"
        next_action = "FOLLOW_UP"
        probabilidad = 20
    else:
        lead_tag = "Unqualified"
        prioridad = "Baja"
        next_action = "NO_ACTION"
        probabilidad = 5

    # "Qualified" (regla MVP): Warm/Hot + click_id o mucho detalle
    if lead_tag in ("Warm", "Hot") and (has_click_id or msg_len >= 250):
        lead_tag = "Qualified"
        prioridad = "Alta"
        next_action = "BOOK_MEETING"
        probabilidad = max(probabilidad, 75)

    # ✅ Override ligero por urgencia alta (sin complicarte)
    if urgencia in ("Lo antes posible", "Durante este mes") and lead_tag in ("Warm", "Hot", "Qualified"):
        prioridad = "Alta"
        next_action = "BOOK_MEETING"
        probabilidad = min(max(probabilidad, 75), 90)

    return {
        "lead_tag": lead_tag,
        "prioridad": prioridad,
        "next_action": next_action,
        "probabilidad": probabilidad,
        "score": score,
        "breakdown": breakdown,
    }


def normalize_request(req: LeadIntakeRequest, idempotency_key: UUID | None):
    # ✅ Validación defensiva de urgencia (antes de compute_triage + DB)
    if idempotency_key is None:
        req.form.urgencia = validate_urgencia_value(req.form.urgencia)

    req.email = normalize_contact_email(req.email)
    if idempotency_key is not None:
        invalid_field = invalid_catalog_field(req)
        if invalid_field:
            raise HTTPException(status_code=422, detail={"field": invalid_field, "code": "INVALID_CATALOG_VALUE"})
        email = normalize_professional_email(req.email)
        if email is None:
            raise HTTPException(status_code=422, detail={"field": "email", "code": "PROFESSIONAL_EMAIL_REQUIRED"})
        req.email = email
        if req.telefono is not None:
            phone = normalize_spanish_phone(req.telefono)
            if phone is None:
                raise HTTPException(status_code=422, detail={"field": "telefono", "code": "SPANISH_PHONE_REQUIRED"})
            req.telefono = phone
        req.form.mensaje = req.form.mensaje.strip()
        if not 20 <= len(req.form.mensaje) <= 4000:
            raise HTTPException(status_code=422, detail={"field": "mensaje", "code": "MESSAGE_LENGTH"})


class AttemptRequest(BaseModel):
    submission_id: UUID
    capability: str = Field(max_length=128)


class ClaimRequest(AttemptRequest):
    input_digest: str = Field(max_length=64)
    commercial_digest: str = Field(max_length=64)
    commercial_payload_digest: str = Field(max_length=64)
    attributed_payload_digest: str | None = Field(default=None, max_length=64)
    commercial: LeadIntakeRequest
    attributed: LeadIntakeRequest | None = None


def require_attribution_authority(
    supplied: str | None = Header(default=None, alias="X-Attribution-Authority-Secret"),
):
    expected = os.getenv("CRM_ATTRIBUTION_AUTHORITY_SECRET")
    if not authority.enabled() or not authority.scope() or not expected or not supplied or not secrets.compare_digest(
        expected.encode(), supplied.encode()
    ):
        raise HTTPException(404, "Not found")


@router.post("/internal/attribution/bootstrap")
async def attribution_bootstrap(_: None = Depends(require_attribution_authority),
                                conn: Connection = Depends(get_db)):
    for _ in range(3):
        key = uuid4()
        now = datetime.now(timezone.utc)
        try:
            capability = await authority.issue_attempt(conn, key, authority.scope(), now)
        except HTTPException as error:
            if error.status_code != 409:
                raise
            continue
        return {"submission_id": key, "capability": capability, "expires_at": now + authority.CAPABILITY_TTL}
    raise HTTPException(503, "Bootstrap unavailable")


@router.post("/internal/attribution/receipt")
async def attribution_receipt(req: AttemptRequest, _: None = Depends(require_attribution_authority),
                              conn: Connection = Depends(get_db)):
    return {"kind": await authority.receipt_status(
        conn, req.submission_id, authority.scope(), req.capability, datetime.now(timezone.utc)
    )}


@router.post("/internal/attribution/withdraw")
async def attribution_withdraw(req: AttemptRequest, _: None = Depends(require_attribution_authority),
                               conn: Connection = Depends(get_db)):
    accepted = await authority.withdraw_known(
        conn, req.submission_id, authority.scope(), req.capability, datetime.now(timezone.utc),
    )
    return {"kind": "SUPPRESSED" if accepted else "NOT_CONCLUSIVE"}


@router.post("/internal/attribution/claim")
async def attribution_claim(req: ClaimRequest, _: None = Depends(require_attribution_authority),
                            conn: Connection = Depends(get_db)):
    now = datetime.now(timezone.utc)
    commercial = req.commercial
    commercial.utm = commercial.attribution = None
    normalize_request(commercial, req.submission_id)
    attributed = req.attributed
    if attributed:
        attributed.utm = None
        attributed.attribution = sanitize(
            attributed.attribution, now, origins=authority.supported_origins(),
            provider_days=authority.retention_limits(), consent_version=authority.consent_version(),
        )
        normalize_request(attributed, req.submission_id)
        projection = attributed.model_copy(update={"attribution": None})
        if authority.fingerprint(projection) != authority.fingerprint(commercial):
            return {"kind": "CONFLICT"}
    return await authority.reserve(conn, req.submission_id, authority.scope(), req.capability, {
        "input": req.input_digest, "commercial": req.commercial_digest,
        "base": req.commercial_payload_digest, "attributed": req.attributed_payload_digest,
    }, commercial, attributed, now)


# ----------------------------
# Endpoint
# ----------------------------
@router.post("/webform")
async def intake_webform(
    req: LeadIntakeRequest,
    _: bool = Depends(get_ingest_secret),  # ✅ auth gate (secret)
    conn: Connection = Depends(get_db),
    idempotency_key: UUID | None = Header(default=None),
    attribution_claim: str | None = Header(default=None, alias="X-Attribution-Claim"),
) -> Dict[str, Any]:
    """
    Inserta/Upsert:
      - contactos (dedupe email) - SIN ON CONFLICT
      - parametros_utm (si viene)
      - formulario_web
      - oportunidades (si lead_tag in Cold/Warm/Hot/Qualified)
      - historial (EVENT::LEAD_CREATED + EVENT::LEAD_QUALIFIED)
    """

    normalize_request(req, idempotency_key)
    now = datetime.now(timezone.utc)
    if "attribution" in req.model_fields_set and not attribution_claim:
        req.attribution = None
    if attribution_claim:
        req.utm = None
        if "attribution" not in req.model_fields_set:
            req.attribution = None
    if attribution_claim and (not authority.enabled() or idempotency_key is None):
        raise HTTPException(409, "Reconciliation required")

    async with conn.transaction():
        claimed_ads = False
        if idempotency_key is not None:
            await authority.lock(conn, idempotency_key)
            now = datetime.now(timezone.utc)
            if attribution_claim:
                req.attribution = sanitize(
                    req.attribution, now, origins=authority.supported_origins(),
                    provider_days=authority.retention_limits(), consent_version=authority.consent_version(),
                )
            if authority.enabled():
                claimed_ads = await authority.accept_claim(conn, idempotency_key, attribution_claim, req, now)
            elif await authority.has_reservation(conn, idempotency_key):
                raise HTTPException(409, "Reconciliation required")
            if "attribution" in req.model_fields_set and not claimed_ads and not attribution_claim:
                # Match the historical fingerprint for equivalent commercial payloads.
                req.model_fields_set.discard("attribution")
            fingerprint = authority.fingerprint(req)
            previous = await conn.fetchrow(
                "SELECT fingerprint, response::text AS response FROM webform_intake_receipts WHERE submission_id = $1",
                idempotency_key,
            )
            if previous:
                if not secrets.compare_digest(previous["fingerprint"], fingerprint):
                    raise HTTPException(status_code=409, detail="Idempotency key already used")
                return {**json.loads(previous["response"]), "replayed": True}
        triage = compute_triage(req, verified_click=claimed_ads and scoreable_click(req.attribution))
        existing_contact = await lock_contact_email(conn, req.email)

        if existing_contact:
            # UPDATE contacto existente
            contact = await conn.fetchrow(
                """
                UPDATE contactos SET
                  nombre = COALESCE($2, nombre),
                  telefono = COALESCE($3, telefono),
                  company_name = COALESCE($4, company_name),
                  company_size = COALESCE($5, company_size),
                  cargo = COALESCE($6, cargo),
                  ciudad = COALESCE($7, ciudad),
                  pais = COALESCE($8, pais),
                  tipo_empresa = COALESCE($9, tipo_empresa),
                  gdpr_consent = COALESCE($10, gdpr_consent),
                  gdpr_consent_date = CASE
                    WHEN $10 AND gdpr_consent_date IS NULL THEN now()
                    ELSE gdpr_consent_date
                  END,
                  marketing_consent = COALESCE($11, marketing_consent),
                  updated_at = now(),
                  created_by = COALESCE(created_by, $12)
                WHERE id = $1
                RETURNING *
                """,
                existing_contact["id"],
                req.nombre,
                req.telefono,
                req.company_name,
                req.company_size,  
                req.cargo,
                req.ciudad,
                req.pais,
                req.tipo_empresa,
                req.gdpr_consent if "gdpr_consent" in req.model_fields_set else None,
                req.marketing_consent if "marketing_consent" in req.model_fields_set else None,
                req.source,
            )
        else:
            # INSERT nuevo contacto
            contact = await conn.fetchrow(
                """
                INSERT INTO contactos (
                  nombre, email, telefono, company_name, company_size, cargo, ciudad, pais, tipo_empresa,
                  origen, estado, pack_asignado, gdpr_consent, gdpr_consent_date,
                  marketing_consent, created_by
                )
                VALUES (
                  $1,$2,$3,$4,$5,$6,$7,$8,$9,
                  'FORMULARIO_WEB','ACTIVO','NO_ASIGNADO',$10, CASE WHEN $10 THEN now() ELSE NULL END,
                  $11, $12
                )
                RETURNING *
                """,
                req.nombre,
                req.email,
                req.telefono,
                req.company_name,
                req.company_size, 
                req.cargo,
                req.ciudad,
                req.pais,
                req.tipo_empresa,
                req.gdpr_consent,
                req.marketing_consent,
                req.source,
            )

        if not contact:
            raise HTTPException(status_code=500, detail="Failed to upsert contact")

        contacto_id = UUID(str(contact["id"]))
        if existing_contact is None:
            await enqueue_contact(conn, contacto_id)

        # 2) utm
        utm_id = None
        if req.utm:
            if req.utm.gclid or req.utm.msclkid or req.utm.li_fat_id:
                existing_utm = await conn.fetchrow(
                    """
                    SELECT id FROM parametros_utm
                    WHERE contacto_id = $1
                      AND gclid IS NOT DISTINCT FROM $2
                      AND msclkid IS NOT DISTINCT FROM $3
                      AND li_fat_id IS NOT DISTINCT FROM $4
                    LIMIT 1
                    """,
                    contacto_id,
                    req.utm.gclid,
                    req.utm.msclkid,
                    req.utm.li_fat_id,
                )

                if existing_utm:
                    row = await conn.fetchrow(
                        """
                        UPDATE parametros_utm SET
                          utm_source = $2,
                          utm_medium = $3,
                          utm_campaign = $4,
                          utm_content = $5,
                          utm_term = $6,
                          adgroup = $7,
                          device = $8,
                          placement = $9,
                          keyword = $10,
                          creative = $11,
                          fbclid = $12,
                          ads_platform = $13,
                          landing_url = $14,
                          referrer_url = $15,
                          first_visit_at = COALESCE(first_visit_at, $16::timestamptz)
                        WHERE id = $1
                        RETURNING id
                        """,
                        existing_utm["id"],
                        req.utm.utm_source,
                        req.utm.utm_medium,
                        req.utm.utm_campaign,
                        req.utm.utm_content,
                        req.utm.utm_term,
                        req.utm.adgroup,
                        req.utm.device,
                        req.utm.placement,
                        req.utm.keyword,
                        req.utm.creative,
                        req.utm.fbclid,
                        req.utm.ads_platform,
                        req.utm.landing_url,
                        req.utm.referrer_url,
                        datetime.fromisoformat(req.utm.first_visit_at.replace("Z", "+00:00")) if req.utm.first_visit_at else None,
                    )
                    utm_id = str(row["id"]) if row else None
                else:
                    row = await conn.fetchrow(
                        """
                        INSERT INTO parametros_utm (
                          contacto_id,
                          utm_source, utm_medium, utm_campaign, utm_content, utm_term,
                          adgroup, device, placement, keyword, creative,
                          gclid, msclkid, li_fat_id, fbclid, ads_platform,
                          landing_url, referrer_url,
                          first_visit_at, created_at
                        )
                        VALUES (
                          $1,
                          $2,$3,$4,$5,$6,
                          $7,$8,$9,$10,$11,
                          $12,$13,$14,$15,$16,
                          $17,$18,
                          $19::timestamptz,
                          now()
                        )
                        RETURNING id
                        """,
                        contacto_id,
                        req.utm.utm_source,
                        req.utm.utm_medium,
                        req.utm.utm_campaign,
                        req.utm.utm_content,
                        req.utm.utm_term,
                        req.utm.adgroup,
                        req.utm.device,
                        req.utm.placement,
                        req.utm.keyword,
                        req.utm.creative,
                        req.utm.gclid,
                        req.utm.msclkid,
                        req.utm.li_fat_id,
                        req.utm.fbclid,
                        req.utm.ads_platform,
                        req.utm.landing_url,
                        req.utm.referrer_url,
                        datetime.fromisoformat(req.utm.first_visit_at.replace("Z", "+00:00")) if req.utm.first_visit_at else None,
                    )
                    utm_id = str(row["id"]) if row else None
            else:
                row = await conn.fetchrow(
                    """
                    INSERT INTO parametros_utm (
                      contacto_id,
                      utm_source, utm_medium, utm_campaign, utm_content, utm_term,
                      adgroup, device, placement, keyword, creative,
                      gclid, msclkid, li_fat_id, fbclid, ads_platform,
                      landing_url, referrer_url, first_visit_at, created_at
                    )
                    VALUES (
                      $1,
                      $2,$3,$4,$5,$6,
                      $7,$8,$9,$10,$11,
                      NULL,NULL,NULL,$12,$13,
                      $14,$15,
                      $16::timestamptz,
                      now()
                    )
                    RETURNING id
                    """,
                    contacto_id,
                    req.utm.utm_source,
                    req.utm.utm_medium,
                    req.utm.utm_campaign,
                    req.utm.utm_content,
                    req.utm.utm_term,
                    req.utm.adgroup,
                    req.utm.device,
                    req.utm.placement,
                    req.utm.keyword,
                    req.utm.creative,
                    req.utm.fbclid,
                    req.utm.ads_platform,
                    req.utm.landing_url,
                    req.utm.referrer_url,
                    datetime.fromisoformat(req.utm.first_visit_at.replace("Z", "+00:00")) if req.utm.first_visit_at else None,
                )
                utm_id = str(row["id"]) if row else None

        # 3) formulario_web
        form = req.form
        formulario = await conn.fetchrow(
            """
            INSERT INTO formulario_web (
              contacto_id,
              servicio_relacionado,
              como_nos_conociste,
              tipo_solucion,
              situacion_infraestructura,
              problema_fiabilidad,
              parte_infraestructura,
              herramientas_conectar,
              tipo_soporte,
              mensaje,
              urgencia,
              submitted_at,
              origen,
              ip_address,
              user_agent
            )
            VALUES (
              $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,
              $11,
              now(), $12, $13, $14
            )
            RETURNING *
            """,
            contacto_id,
            form.servicio_relacionado,
            form.como_nos_conociste,
            form.tipo_solucion,
            form.situacion_infraestructura,
            form.problema_fiabilidad,
            form.parte_infraestructura,
            form.herramientas_conectar,
            form.tipo_soporte,
            form.mensaje,
            form.urgencia,
            form.origen or "Formulario web",
            form.ip_address,
            form.user_agent,
        )

        formulario_id = UUID(str(formulario["id"])) if formulario else None

        # 4) oportunidad (si aplica)
        oportunidad_id = None
        if triage["lead_tag"] in ("Cold", "Warm", "Hot", "Qualified"):
            deal_name = f"{form.servicio_relacionado} - {req.company_name or req.nombre}"
            attribution = None
            if req.utm and utm_id:
                platform = (req.utm.ads_platform or "").strip().upper()
                fields = {"GOOGLE": "gclid", "BING": "msclkid", "LINKEDIN": "li_fat_id", "FACEBOOK": "fbclid"}
                field = fields.get(platform)
                click_id = (getattr(req.utm, field) or "").strip() if field else ""
                if 0 < len(click_id) <= 255:
                    attribution = {
                        "utm_id": utm_id,
                        "platform": platform,
                        "click_id": click_id,
                        "utm_campaign": req.utm.utm_campaign,
                        "utm_source": req.utm.utm_source,
                        "utm_medium": req.utm.utm_medium,
                    }
            oportunidad = await conn.fetchrow(
                """
                INSERT INTO oportunidades (
                  contacto_id,
                  formulario_id,
                  deal_name,
                  estado,
                  lead_tag,
                  prioridad,
                  urgencia,
                  next_action,
                  probabilidad,
                  pack,
                  conversion_attribution,
                  created_at,
                  updated_at
                )
                VALUES (
                  $1,$2,$3,
                  'Nuevo',
                  $4,$5,$6,$7,$8,
                  'NO_ASIGNADO',
                  $9::jsonb,
                  now(), now()
                )
                RETURNING id
                """,
                contacto_id,
                formulario_id,
                deal_name,
                triage["lead_tag"],
                triage["prioridad"],
                form.urgencia,
                triage["next_action"],
                triage["probabilidad"],
                attribution,
            )
            oportunidad_id = UUID(str(oportunidad["id"])) if oportunidad else None

        # 5) historial: eventos
        await conn.execute(
            """
            INSERT INTO historial (
              contacto_id, oportunidad_id, type, subject, notes,
              activity_date, created_by, created_at
            )
            VALUES ($1,$2,'NOTE','EVENT::LEAD_CREATED',$3, now(), $4, now())
            """,
            contacto_id,
            oportunidad_id,
            f'{{"source":"{req.source}"}}',
            req.source,
        )

        # Incluimos urgencia y breakdown (ya trae urgencia dentro)
        await conn.execute(
            """
            INSERT INTO historial (
              contacto_id, oportunidad_id, type, subject, notes,
              activity_date, created_by, created_at
            )
            VALUES ($1,$2,'NOTE','EVENT::LEAD_QUALIFIED',$3, now(), $4, now())
            """,
            contacto_id,
            oportunidad_id,
            (
                "{"
                f"\"lead_tag\":\"{triage['lead_tag']}\","
                f"\"priority\":\"{triage['prioridad']}\","
                f"\"next_action_key\":\"{triage['next_action']}\","
                f"\"score\":{triage['score']},"
                f"\"urgencia\":{('\"'+form.urgencia+'\"') if form.urgencia else 'null'},"
                f"\"utm_id\":{('\"'+utm_id+'\"') if utm_id else 'null'},"
                f"\"formulario_id\":{('\"'+str(formulario_id)+'\"') if formulario_id else 'null'},"
                f"\"breakdown\":{triage['breakdown']}"
                "}"
            ),
            req.source,
        )

        if claimed_ads:
            await authority.save_snapshot(conn, formulario_id, idempotency_key, req.attribution, req.email, now)

        if formulario_id:
            await conn.execute(
                """
                INSERT INTO webform_qualification (
                    formulario_id, policy_version, score, lead_tag, prioridad,
                    next_action, probabilidad, breakdown
                ) VALUES ($1, 'commercial-v1', $2, $3, $4, $5, $6, $7::text::jsonb)
                """,
                formulario_id, triage["score"], triage["lead_tag"], triage["prioridad"],
                triage["next_action"], triage["probabilidad"], json.dumps(triage["breakdown"]),
            )

        form_notification_queued = False
        if formulario_id and os.environ.get("CRM_FORM_NOTIFICATIONS_ENABLED") == "1":
            form_notification_queued = await enqueue_form(conn, formulario_id)

        response = {
            "contact_id": str(contacto_id),
            "formulario_id": str(formulario_id) if formulario_id else None,
            "utm_id": utm_id,
            "oportunidad_id": str(oportunidad_id) if oportunidad_id else None,
            "triage": triage,
            "form_notification_queued": form_notification_queued,
        }
        if idempotency_key is not None:
            await conn.execute(
                "INSERT INTO webform_intake_receipts (submission_id, fingerprint, response) VALUES ($1, $2, $3::text::jsonb)",
                idempotency_key,
                fingerprint,
                json.dumps(jsonable_encoder(response)),
            )
    return response
