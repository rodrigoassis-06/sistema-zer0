from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_user, require_roles
from app.models.user import User
from app.models.operations import (
    TeamMember,
    Supplier,
    QueueItem,
    MonthlyGoal,
    WhatsAppReminder,
)

router = APIRouter(prefix="/operations", tags=["Operações & Equipe"])


# ================= SCHEMAS =================
class TeamMemberIn(BaseModel):
    name: str
    role: str = "Especialista"
    phone: Optional[str] = None
    email: Optional[str] = None
    commission: int = 40
    services_count: int = 0
    commission_total: float = 0.0
    status: str = "ativo"


class SupplierIn(BaseModel):
    name: str
    category: str = "Geral"
    contact: Optional[str] = None
    phone: Optional[str] = None
    paymentTerms: Optional[str] = "A Combinar"
    status: str = "ativo"


class QueueItemIn(BaseModel):
    customer: str
    service: str
    staff: Optional[str] = "A definir"
    time: Optional[str] = None
    arrival: Optional[str] = None
    status: str = "aguardando"
    position: Optional[int] = None


class GoalIn(BaseModel):
    targetRevenue: float = 25000.0
    targetAppts: int = 150
    workDays: int = 22


class WhatsAppReminderIn(BaseModel):
    customer: str
    phone: str
    service: str
    date: Optional[str] = "Hoje"
    time: Optional[str] = "14:00"
    status: str = "pendente"


# ================= EQUIPE (ADMIN PARA GESTÃO) =================
@router.get("/team")
def list_team(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(TeamMember).filter(TeamMember.tenant_id == current_user.tenant_id).order_by(TeamMember.created_at.asc()).all()
    is_admin = current_user.role == "ADMIN"
    return [
        {
            "id": r.id,
            "name": r.name,
            "role": r.role,
            "phone": r.phone or "",
            "email": r.email or "",
            "commission": r.commission if is_admin else 0,
            "services_count": r.services_count,
            "commission_total": float(r.commission_total or 0) if is_admin else 0.0,
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/team", status_code=status.HTTP_201_CREATED)
def create_team_member(
    payload: TeamMemberIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = TeamMember(
        tenant_id=current_user.tenant_id,
        name=payload.name.strip(),
        role=payload.role.strip() or "Especialista",
        phone=payload.phone,
        email=payload.email,
        commission=payload.commission,
        services_count=payload.services_count,
        commission_total=Decimal(str(payload.commission_total)),
        status=payload.status,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "name": item.name,
        "role": item.role,
        "phone": item.phone or "",
        "email": item.email or "",
        "commission": item.commission,
        "services_count": item.services_count,
        "commission_total": float(item.commission_total or 0),
        "status": item.status,
    }


@router.put("/team/{member_id}")
def update_team_member(
    member_id: str,
    payload: TeamMemberIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = db.query(TeamMember).filter(TeamMember.id == member_id, TeamMember.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Colaborador não encontrado")
    item.name = payload.name.strip()
    item.role = payload.role.strip() or item.role
    item.phone = payload.phone
    item.email = payload.email
    item.commission = payload.commission
    item.status = payload.status
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "name": item.name,
        "role": item.role,
        "phone": item.phone or "",
        "email": item.email or "",
        "commission": item.commission,
        "services_count": item.services_count,
        "commission_total": float(item.commission_total or 0),
        "status": item.status,
    }


@router.delete("/team/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_team_member(
    member_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = db.query(TeamMember).filter(TeamMember.id == member_id, TeamMember.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Colaborador não encontrado")
    db.delete(item)
    db.commit()
    return None


# ================= FORNECEDORES =================
@router.get("/suppliers")
def list_suppliers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(Supplier).filter(Supplier.tenant_id == current_user.tenant_id).order_by(Supplier.created_at.asc()).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "category": r.category,
            "contact": r.contact or "—",
            "phone": r.phone or "—",
            "paymentTerms": r.payment_terms or "A Combinar",
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/suppliers", status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = Supplier(
        tenant_id=current_user.tenant_id,
        name=payload.name.strip(),
        category=payload.category.strip() or "Geral",
        contact=payload.contact,
        phone=payload.phone,
        payment_terms=payload.paymentTerms or "A Combinar",
        status=payload.status,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "contact": item.contact or "—",
        "phone": item.phone or "—",
        "paymentTerms": item.payment_terms or "A Combinar",
        "status": item.status,
    }


@router.put("/suppliers/{supplier_id}")
def update_supplier(
    supplier_id: str,
    payload: SupplierIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(Supplier).filter(Supplier.id == supplier_id, Supplier.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Fornecedor não encontrado")
    item.name = payload.name.strip()
    item.category = payload.category.strip() or "Geral"
    item.contact = payload.contact
    item.phone = payload.phone
    item.payment_terms = payload.paymentTerms or "A Combinar"
    item.status = payload.status
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "contact": item.contact or "—",
        "phone": item.phone or "—",
        "paymentTerms": item.payment_terms or "A Combinar",
        "status": item.status,
    }


@router.delete("/suppliers/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supplier(
    supplier_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(Supplier).filter(Supplier.id == supplier_id, Supplier.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Fornecedor não encontrado")
    db.delete(item)
    db.commit()
    return None


# ================= FILA DE ATENDIMENTO =================
@router.get("/queue")
def list_queue(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(QueueItem).filter(QueueItem.tenant_id == current_user.tenant_id).order_by(QueueItem.position.asc(), QueueItem.created_at.asc()).all()
    return [
        {
            "id": r.id,
            "position": r.position,
            "customer": r.customer,
            "service": r.service,
            "staff": r.staff or "A definir",
            "time": r.time or "",
            "arrival": r.arrival or "",
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/queue", status_code=status.HTTP_201_CREATED)
def create_queue_item(
    payload: QueueItemIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = db.query(QueueItem).filter(QueueItem.tenant_id == current_user.tenant_id).count()
    now_hm = datetime.now().strftime("%H:%M")
    item = QueueItem(
        tenant_id=current_user.tenant_id,
        position=payload.position or (count + 1),
        customer=payload.customer.strip(),
        service=payload.service.strip(),
        staff=payload.staff or "A definir",
        time=payload.time or now_hm,
        arrival=payload.arrival or now_hm,
        status=payload.status,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "position": item.position,
        "customer": item.customer,
        "service": item.service,
        "staff": item.staff or "A definir",
        "time": item.time or "",
        "arrival": item.arrival or "",
        "status": item.status,
    }


@router.put("/queue/{item_id}")
def update_queue_item(
    item_id: str,
    payload: QueueItemIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(QueueItem).filter(QueueItem.id == item_id, QueueItem.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Registro da fila não encontrado")
    if payload.status == "em_atendimento":
        db.query(QueueItem).filter(
            QueueItem.tenant_id == current_user.tenant_id,
            QueueItem.status == "em_atendimento",
            QueueItem.id != item_id,
        ).update({"status": "aguardando"})
    item.status = payload.status
    if payload.customer:
        item.customer = payload.customer.strip()
    if payload.service:
        item.service = payload.service.strip()
    if payload.staff:
        item.staff = payload.staff
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "position": item.position,
        "customer": item.customer,
        "service": item.service,
        "staff": item.staff or "A definir",
        "time": item.time or "",
        "arrival": item.arrival or "",
        "status": item.status,
    }


@router.delete("/queue/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_queue_item(
    item_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(QueueItem).filter(QueueItem.id == item_id, QueueItem.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Registro da fila não encontrado")
    db.delete(item)
    db.commit()
    return None


# ================= META MENSAL (ADMIN) =================
@router.get("/goal")
def get_monthly_goal(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    goal = db.query(MonthlyGoal).filter(MonthlyGoal.tenant_id == current_user.tenant_id).first()
    if not goal:
        goal = MonthlyGoal(tenant_id=current_user.tenant_id, target_revenue=Decimal("25000"), target_appts=150, work_days=22)
        db.add(goal)
        db.commit()
        db.refresh(goal)
    return {
        "targetRevenue": float(goal.target_revenue),
        "targetAppts": goal.target_appts,
        "workDays": goal.work_days,
    }


@router.put("/goal")
def update_monthly_goal(
    payload: GoalIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    goal = db.query(MonthlyGoal).filter(MonthlyGoal.tenant_id == current_user.tenant_id).first()
    if not goal:
        goal = MonthlyGoal(tenant_id=current_user.tenant_id)
        db.add(goal)
    goal.target_revenue = Decimal(str(payload.targetRevenue))
    goal.target_appts = payload.targetAppts
    goal.work_days = payload.workDays
    goal.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(goal)
    return {
        "targetRevenue": float(goal.target_revenue),
        "targetAppts": goal.target_appts,
        "workDays": goal.work_days,
    }


# ================= WHATSAPP LEMBRETES =================
@router.get("/whatsapp")
def list_whatsapp_reminders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(WhatsAppReminder).filter(WhatsAppReminder.tenant_id == current_user.tenant_id).order_by(WhatsAppReminder.created_at.asc()).all()
    return [
        {
            "id": r.id,
            "customer": r.customer,
            "phone": r.phone,
            "service": r.service,
            "date": r.date_label or "Hoje",
            "time": r.time or "14:00",
            "status": r.status,
        }
        for r in rows
    ]


@router.put("/whatsapp/{reminder_id}")
def update_whatsapp_reminder(
    reminder_id: str,
    payload: WhatsAppReminderIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(WhatsAppReminder).filter(WhatsAppReminder.id == reminder_id, WhatsAppReminder.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Lembrete não encontrado")
    item.status = payload.status
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "customer": item.customer,
        "phone": item.phone,
        "service": item.service,
        "date": item.date_label or "Hoje",
        "time": item.time or "14:00",
        "status": item.status,
    }
