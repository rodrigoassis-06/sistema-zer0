import time
from collections import defaultdict
from datetime import datetime, date, time as dt_time, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.tenant import Tenant
from app.models.service import Service
from app.models.customer import Customer
from app.models.appointment import Appointment
from app.models.user import User
from app.models.operations import NpsReview, ScheduleBlock

router = APIRouter(prefix="/public/booking", tags=["Auto-Agendamento Público"])

# Rate limit simples contra spam de agendamentos públicos (máx. 10/min por IP)
_BOOKING_HITS: dict[str, list[float]] = defaultdict(list)


def _check_public_rate_limit(ip: str):
    now = time.monotonic()
    recent = [t for t in _BOOKING_HITS[ip] if now - t < 60]
    _BOOKING_HITS[ip] = recent
    if len(recent) >= 10:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas solicitações em sequência. Aguarde um momento e tente novamente.",
        )
    _BOOKING_HITS[ip].append(now)


def _resolve_tenant(db: Session, slug: Optional[str] = None) -> Tenant:
    if slug:
        tenant = db.query(Tenant).filter(Tenant.slug == slug.strip(), Tenant.is_active == True).first()
        if tenant:
            return tenant
    tenant = db.query(Tenant).filter(Tenant.is_active == True).order_by(Tenant.created_at.asc()).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Empresa não encontrada para agendamento")
    return tenant


class PublicBookIn(BaseModel):
    slug: Optional[str] = None
    service_id: str
    date: str  # YYYY-MM-DD
    time: str  # HH:MM
    customer_name: str
    customer_phone: str
    customer_email: Optional[str] = ""
    notes: Optional[str] = ""


@router.get("/info")
def get_public_booking_info(
    slug: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    tenant = _resolve_tenant(db, slug)
    services = (
        db.query(Service)
        .filter(Service.tenant_id == tenant.id, Service.is_active == True)
        .order_by(Service.name.asc())
        .all()
    )
    return {
        "company_name": tenant.name,
        "slug": tenant.slug,
        "services": [
            {
                "id": s.id,
                "name": s.name,
                "description": s.description or "",
                "duration_minutes": s.duration_minutes or 45,
                "price": float(s.price or 0),
            }
            for s in services
        ],
    }


@router.get("/slots")
def get_available_slots(
    date_str: str = Query(..., alias="date"),
    service_id: Optional[str] = Query(default=None),
    slug: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    tenant = _resolve_tenant(db, slug)
    try:
        target_date = date.fromisoformat(date_str)
    except ValueError:
        raise HTTPException(status_code=400, detail="Data inválida. Use o formato YYYY-MM-DD.")

    duration_min = 45
    if service_id:
        srv = db.query(Service).filter(Service.id == service_id, Service.tenant_id == tenant.id).first()
        if srv and srv.duration_minutes:
            duration_min = int(srv.duration_minutes)

    day_start = datetime.combine(target_date, dt_time(0, 0))
    day_end = datetime.combine(target_date, dt_time(23, 59, 59))
    existing = (
        db.query(Appointment)
        .filter(
            Appointment.tenant_id == tenant.id,
            Appointment.start_time >= day_start,
            Appointment.start_time <= day_end,
            Appointment.status != "CANCELLED",
        )
        .all()
    )

    # Carrega bloqueios da data (feriados, almoço, folgas)
    day_blocks = (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.tenant_id == tenant.id, ScheduleBlock.block_date == date_str)
        .all()
    )

    def _is_blocked(slot_start: datetime, slot_end: datetime) -> bool:
        for blk in day_blocks:
            if blk.all_day:
                return True
            try:
                bh1, bm1 = [int(x) for x in (blk.start_time or "00:00").split(":")[:2]]
                bh2, bm2 = [int(x) for x in (blk.end_time or "23:59").split(":")[:2]]
                b_start = datetime.combine(target_date, dt_time(bh1, bm1))
                b_end = datetime.combine(target_date, dt_time(bh2, bm2))
                if not (slot_end <= b_start or slot_start >= b_end):
                    return True
            except Exception:
                pass
        return False

    # Gera grade de horários das 08:00 às 18:00 (intervalo de 30 min)
    slots = []
    cursor = datetime.combine(target_date, dt_time(8, 0))
    closing = datetime.combine(target_date, dt_time(18, 0))
    now_local = datetime.now()

    while cursor + timedelta(minutes=duration_min) <= closing:
        slot_end = cursor + timedelta(minutes=duration_min)
        # Ignora horários passados se for hoje
        is_past = target_date == now_local.date() and cursor <= now_local
        has_conflict = any(
            not (slot_end <= a.start_time or cursor >= a.end_time)
            for a in existing
        )
        if not is_past and not has_conflict and not _is_blocked(cursor, slot_end):
            slots.append(cursor.strftime("%H:%M"))
        cursor += timedelta(minutes=30)

    return {"date": date_str, "duration_minutes": duration_min, "slots": slots}


@router.post("/book", status_code=status.HTTP_201_CREATED)
def create_public_booking(
    payload: PublicBookIn,
    http_request: Request,
    db: Session = Depends(get_db),
):
    ip = http_request.client.host if http_request.client else "unknown"
    _check_public_rate_limit(ip)

    tenant = _resolve_tenant(db, payload.slug)
    srv = (
        db.query(Service)
        .filter(Service.id == payload.service_id, Service.tenant_id == tenant.id, Service.is_active == True)
        .first()
    )
    if not srv:
        raise HTTPException(status_code=404, detail="Serviço selecionado não está disponível.")

    try:
        target_date = date.fromisoformat(payload.date)
        hh, mm = [int(x) for x in payload.time.split(":")[:2]]
        start_dt = datetime.combine(target_date, dt_time(hh, mm))
    except Exception:
        raise HTTPException(status_code=400, detail="Data ou horário inválido.")

    duration_min = int(srv.duration_minutes or 45)
    end_dt = start_dt + timedelta(minutes=duration_min)

    # Verifica conflito antes de gravar
    conflict = (
        db.query(Appointment)
        .filter(
            Appointment.tenant_id == tenant.id,
            Appointment.status != "CANCELLED",
            Appointment.start_time < end_dt,
            Appointment.end_time > start_dt,
        )
        .first()
    )
    if conflict:
        raise HTTPException(status_code=409, detail="Este horário acabou de ser reservado. Escolha outro horário livre.")

    # Verifica bloqueios de agenda no dia selecionado
    day_blocks = (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.tenant_id == tenant.id, ScheduleBlock.block_date == payload.date)
        .all()
    )
    for blk in day_blocks:
        if blk.all_day:
            raise HTTPException(status_code=409, detail=f"Agenda indisponível nesta data ({blk.title}).")
        try:
            bh1, bm1 = [int(x) for x in (blk.start_time or "00:00").split(":")[:2]]
            bh2, bm2 = [int(x) for x in (blk.end_time or "23:59").split(":")[:2]]
            b_start = datetime.combine(target_date, dt_time(bh1, bm1))
            b_end = datetime.combine(target_date, dt_time(bh2, bm2))
            if not (end_dt <= b_start or start_dt >= b_end):
                raise HTTPException(status_code=409, detail=f"Horário indisponível ({blk.title}). Escolha outro horário.")
        except HTTPException:
            raise
        except Exception:
            pass

    # Busca ou cria o cliente automaticamente
    clean_phone = payload.customer_phone.strip()
    clean_name = payload.customer_name.strip()
    if len(clean_name) < 2 or len(clean_phone) < 8:
        raise HTTPException(status_code=400, detail="Informe nome completo e WhatsApp válido.")

    customer = (
        db.query(Customer)
        .filter(Customer.tenant_id == tenant.id, Customer.phone == clean_phone)
        .first()
    )
    if not customer:
        customer = Customer(
            tenant_id=tenant.id,
            name=clean_name,
            phone=clean_phone,
            email=(payload.customer_email or "").strip() or None,
            notes="Cadastrado via Auto-Agendamento Online",
        )
        db.add(customer)
        db.flush()

    prof = db.query(User).filter(User.tenant_id == tenant.id, User.is_active == True).first()
    note_text = "Agendamento Online"
    if payload.notes and payload.notes.strip():
        note_text = f"Agendamento Online · {payload.notes.strip()}"

    appt = Appointment(
        tenant_id=tenant.id,
        customer_id=customer.id,
        service_id=srv.id,
        professional_id=prof.id if prof else None,
        start_time=start_dt,
        end_time=end_dt,
        status="PENDING",
        notes=note_text,
    )
    db.add(appt)
    db.commit()
    db.refresh(appt)

    return {
        "protocol": appt.id[:8].upper(),
        "company_name": tenant.name,
        "service_name": srv.name,
        "price": float(srv.price or 0),
        "date": payload.date,
        "time": payload.time,
        "customer_name": customer.name,
        "status": appt.status,
    }


class PublicNpsIn(BaseModel):
    slug: Optional[str] = None
    customer_name: str
    service_name: Optional[str] = ""
    score: int
    comment: Optional[str] = ""


@router.post("/nps", status_code=status.HTTP_201_CREATED)
def submit_public_nps(
    payload: PublicNpsIn,
    http_request: Request,
    db: Session = Depends(get_db),
):
    ip = http_request.client.host if http_request.client else "unknown"
    _check_public_rate_limit(ip)
    tenant = _resolve_tenant(db, payload.slug)

    clean_name = (payload.customer_name or "").strip()
    if len(clean_name) < 2:
        raise HTTPException(status_code=400, detail="Informe seu nome para enviar a avaliação.")
    score = max(1, min(5, int(payload.score)))

    cust = db.query(Customer).filter(Customer.tenant_id == tenant.id, Customer.name.ilike(clean_name)).first()
    review = NpsReview(
        tenant_id=tenant.id,
        customer_id=cust.id if cust else None,
        customer_name=clean_name,
        service_name=(payload.service_name or "").strip(),
        score=score,
        comment=(payload.comment or "").strip()[:500],
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return {
        "id": review.id,
        "company_name": tenant.name,
        "score": review.score,
        "message": "Avaliação registrada com sucesso!",
    }
