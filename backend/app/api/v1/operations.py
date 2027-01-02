import io
import json
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, date, timezone, timedelta
from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_db, get_current_user, require_roles
from app.models.tenant import Tenant
from app.models.user import User
from app.models.customer import Customer
from app.models.service import Service
from app.models.appointment import Appointment
from app.models.transaction import Transaction
from app.models.operations import (
    TeamMember,
    Supplier,
    QueueItem,
    MonthlyGoal,
    WhatsAppReminder,
    Quote,
    InventoryItem,
    CashRegisterSession,
    CashMovement,
    RecurringEntry,
    ClientPackage,
    NpsReview,
    FinancialCategory,
    PurchaseOrder,
    AuditLog,
    ServiceOrder,
    ScheduleBlock,
)
from app.models.fiscal import FiscalInvoice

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


# ================= ORÇAMENTOS / PROPOSTAS =================
class QuoteItemSchema(BaseModel):
    description: str
    qty: float = 1
    unit_price: float = 0.0


class QuoteIn(BaseModel):
    customer_name: str
    customer_phone: Optional[str] = ""
    title: str
    items: List[QuoteItemSchema] = []
    discount: float = 0.0
    valid_until: Optional[str] = ""
    status: str = "enviado"
    notes: Optional[str] = ""


def _serialize_quote(q: Quote):
    try:
        items = json.loads(q.items_json or "[]")
    except Exception:
        items = []
    return {
        "id": q.id,
        "code": q.code,
        "customer_name": q.customer_name,
        "customer_phone": q.customer_phone or "",
        "title": q.title,
        "items": items,
        "discount": float(q.discount or 0),
        "total_amount": float(q.total_amount or 0),
        "valid_until": q.valid_until or "",
        "status": q.status,
        "notes": q.notes or "",
        "created_at": q.created_at.strftime("%Y-%m-%d") if q.created_at else date.today().isoformat(),
    }


def _calc_quote_total(items: List[QuoteItemSchema], discount: float) -> Decimal:
    subtotal = sum(Decimal(str(i.qty)) * Decimal(str(i.unit_price)) for i in items)
    total = subtotal - Decimal(str(discount or 0))
    return total if total > 0 else Decimal("0.00")


@router.get("/quotes")
def list_quotes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(Quote).filter(Quote.tenant_id == current_user.tenant_id).order_by(Quote.created_at.desc()).all()
    return [_serialize_quote(r) for r in rows]


@router.post("/quotes", status_code=status.HTTP_201_CREATED)
def create_quote(
    payload: QuoteIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = db.query(Quote).filter(Quote.tenant_id == current_user.tenant_id).count()
    code = f"ORC-{count + 1:03d}"
    items_dicts = [i.model_dump() for i in payload.items]
    total = _calc_quote_total(payload.items, payload.discount)
    q = Quote(
        tenant_id=current_user.tenant_id,
        code=code,
        customer_name=payload.customer_name.strip(),
        customer_phone=(payload.customer_phone or "").strip(),
        title=payload.title.strip(),
        items_json=json.dumps(items_dicts, ensure_ascii=False),
        discount=Decimal(str(payload.discount or 0)),
        total_amount=total,
        valid_until=(payload.valid_until or "").strip(),
        status=payload.status or "enviado",
        notes=(payload.notes or "").strip(),
    )
    db.add(q)
    db.commit()
    db.refresh(q)
    return _serialize_quote(q)


@router.put("/quotes/{quote_id}")
def update_quote(
    quote_id: str,
    payload: QuoteIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Quote).filter(Quote.id == quote_id, Quote.tenant_id == current_user.tenant_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Orçamento não encontrado")
    items_dicts = [i.model_dump() for i in payload.items]
    q.customer_name = payload.customer_name.strip()
    q.customer_phone = (payload.customer_phone or "").strip()
    q.title = payload.title.strip()
    q.items_json = json.dumps(items_dicts, ensure_ascii=False)
    q.discount = Decimal(str(payload.discount or 0))
    q.total_amount = _calc_quote_total(payload.items, payload.discount)
    q.valid_until = (payload.valid_until or "").strip()
    q.status = payload.status or q.status
    q.notes = (payload.notes or "").strip()
    db.commit()
    db.refresh(q)
    return _serialize_quote(q)


@router.post("/quotes/{quote_id}/approve")
def approve_quote(
    quote_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    q = db.query(Quote).filter(Quote.id == quote_id, Quote.tenant_id == current_user.tenant_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Orçamento não encontrado")
    already_approved = q.status == "aprovado"
    q.status = "aprovado"
    trx_id = None
    if not already_approved and float(q.total_amount or 0) > 0:
        today = date.today()
        trx = Transaction(
            tenant_id=current_user.tenant_id,
            type="INCOME",
            category="Orçamentos",
            amount=q.total_amount,
            due_date=today,
            payment_date=None,
            status="PENDING",
            payment_method="PIX",
            notes=f"{q.code} - {q.title} ({q.customer_name})",
        )
        db.add(trx)
        db.flush()
        trx_id = trx.id
    db.commit()
    db.refresh(q)
    return {"quote": _serialize_quote(q), "transaction_id": trx_id}


@router.delete("/quotes/{quote_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_quote(
    quote_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    q = db.query(Quote).filter(Quote.id == quote_id, Quote.tenant_id == current_user.tenant_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Orçamento não encontrado")
    db.delete(q)
    db.commit()
    return None


# ================= ESTOQUE / INSUMOS =================
class InventoryItemIn(BaseModel):
    name: str
    sku: Optional[str] = ""
    category: str = "Insumos"
    unit: str = "un"
    quantity: int = 0
    min_quantity: int = 5
    unit_cost: float = 0.0
    supplier_name: Optional[str] = ""
    status: str = "ativo"


class InventoryAdjustIn(BaseModel):
    delta: int


def _serialize_inventory(item: InventoryItem):
    return {
        "id": item.id,
        "name": item.name,
        "sku": item.sku or "",
        "category": item.category or "Insumos",
        "unit": item.unit or "un",
        "quantity": item.quantity,
        "min_quantity": item.min_quantity,
        "unit_cost": float(item.unit_cost or 0),
        "supplier_name": item.supplier_name or "",
        "status": item.status,
        "low_stock": item.quantity <= item.min_quantity,
    }


@router.get("/inventory")
def list_inventory(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(InventoryItem).filter(InventoryItem.tenant_id == current_user.tenant_id).order_by(InventoryItem.name.asc()).all()
    return [_serialize_inventory(r) for r in rows]


@router.post("/inventory", status_code=status.HTTP_201_CREATED)
def create_inventory_item(
    payload: InventoryItemIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = InventoryItem(
        tenant_id=current_user.tenant_id,
        name=payload.name.strip(),
        sku=(payload.sku or "").strip(),
        category=payload.category.strip() or "Insumos",
        unit=payload.unit.strip() or "un",
        quantity=max(0, payload.quantity),
        min_quantity=max(0, payload.min_quantity),
        unit_cost=Decimal(str(payload.unit_cost or 0)),
        supplier_name=(payload.supplier_name or "").strip(),
        status=payload.status or "ativo",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize_inventory(item)


@router.put("/inventory/{item_id}")
def update_inventory_item(
    item_id: str,
    payload: InventoryItemIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id, InventoryItem.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item de estoque não encontrado")
    item.name = payload.name.strip()
    item.sku = (payload.sku or "").strip()
    item.category = payload.category.strip() or "Insumos"
    item.unit = payload.unit.strip() or "un"
    item.quantity = max(0, payload.quantity)
    item.min_quantity = max(0, payload.min_quantity)
    item.unit_cost = Decimal(str(payload.unit_cost or 0))
    item.supplier_name = (payload.supplier_name or "").strip()
    item.status = payload.status or "ativo"
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return _serialize_inventory(item)


@router.patch("/inventory/{item_id}/adjust")
def adjust_inventory_item(
    item_id: str,
    payload: InventoryAdjustIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id, InventoryItem.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item de estoque não encontrado")
    item.quantity = max(0, item.quantity + payload.delta)
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return _serialize_inventory(item)


@router.delete("/inventory/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_inventory_item(
    item_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id, InventoryItem.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item de estoque não encontrado")
    db.delete(item)
    db.commit()
    return None


# ================= PÓS-VENDA & RETENÇÃO (INATIVOS + RETORNO WHATSAPP) =================
@router.get("/retention")
def get_retention_radar(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    customers = db.query(Customer).filter(Customer.tenant_id == current_user.tenant_id).order_by(Customer.name.asc()).all()
    appts = (
        db.query(Appointment)
        .filter(Appointment.tenant_id == current_user.tenant_id, Appointment.status != "CANCELLED")
        .order_by(Appointment.start_time.desc())
        .all()
    )
    last_appt_by_customer = {}
    for a in appts:
        if a.customer_id not in last_appt_by_customer:
            last_appt_by_customer[a.customer_id] = a

    now = datetime.now()
    items = []
    for c in customers:
        last_a = last_appt_by_customer.get(c.id)
        if not last_a:
            items.append({
                "id": c.id,
                "customer": c.name,
                "phone": c.phone or "",
                "category": "inativo",
                "label": "Sem agendamento recente",
                "days_since": 30,
                "last_service": "Primeiro retorno / Reativação",
                "last_date": "—",
                "suggested_message": f"Olá {c.name.split()[0]}, tudo bem? Faz tempo que não conversamos! Gostaria de agendar um novo horário conosco esta semana?",
            })
        else:
            delta_days = (now.date() - last_a.start_time.date()).days
            srv_name = last_a.service.name if last_a.service else "Atendimento"
            if delta_days >= 30:
                items.append({
                    "id": c.id,
                    "customer": c.name,
                    "phone": c.phone or "",
                    "category": "inativo",
                    "label": f"Inativo há {delta_days} dias",
                    "days_since": delta_days,
                    "last_service": srv_name,
                    "last_date": last_a.start_time.strftime("%d/%m/%Y"),
                    "suggested_message": f"Olá {c.name.split()[0]}, tudo bem? Já faz {delta_days} dias desde seu último atendimento ({srv_name}). Temos horários livres esta semana, deseja agendar seu retorno?",
                })
            else:
                items.append({
                    "id": c.id,
                    "customer": c.name,
                    "phone": c.phone or "",
                    "category": "pos_venda",
                    "label": "Pós-venda / Acompanhamento",
                    "days_since": max(0, delta_days),
                    "last_service": srv_name,
                    "last_date": last_a.start_time.strftime("%d/%m/%Y"),
                    "suggested_message": f"Olá {c.name.split()[0]}! Passando para saber como foi sua experiência no serviço de {srv_name}. Estamos à disposição sempre que precisar!",
                })
    return items


# ================= ETAPA 3: CONTROLE DE CAIXA DIÁRIO =================
class CashOpenIn(BaseModel):
    opening_balance: float = 0.0
    notes: Optional[str] = ""


class CashMoveIn(BaseModel):
    kind: str = "entrada"  # entrada, saida, sangria, suprimento
    payment_method: str = "PIX"
    description: str
    amount: float


class CashCloseIn(BaseModel):
    notes: Optional[str] = ""


def _build_cash_summary(db: Session, tenant_id: str):
    sess = (
        db.query(CashRegisterSession)
        .filter(CashRegisterSession.tenant_id == tenant_id, CashRegisterSession.status == "aberto")
        .order_by(CashRegisterSession.opened_at.desc())
        .first()
    )
    history = (
        db.query(CashRegisterSession)
        .filter(CashRegisterSession.tenant_id == tenant_id, CashRegisterSession.status == "fechado")
        .order_by(CashRegisterSession.closed_at.desc())
        .limit(10)
        .all()
    )
    movements = []
    totals = {"entrada": 0.0, "saida": 0.0, "sangria": 0.0, "suprimento": 0.0, "pix": 0.0, "cartao": 0.0, "dinheiro": 0.0, "saldo_atual": 0.0}
    if sess:
        rows = (
            db.query(CashMovement)
            .filter(CashMovement.session_id == sess.id)
            .order_by(CashMovement.created_at.desc())
            .all()
        )
        totals["saldo_atual"] = float(sess.opening_balance or 0)
        for m in rows:
            val = float(m.amount or 0)
            if m.kind in totals:
                totals[m.kind] += val
            if m.kind in ("entrada", "suprimento"):
                totals["saldo_atual"] += val
            else:
                totals["saldo_atual"] -= val
            pm = (m.payment_method or "").lower()
            if m.kind == "entrada":
                if "pix" in pm:
                    totals["pix"] += val
                elif "cart" in pm or "créd" in pm or "déb" in pm:
                    totals["cartao"] += val
                else:
                    totals["dinheiro"] += val
            movements.append({
                "id": m.id,
                "kind": m.kind,
                "payment_method": m.payment_method,
                "description": m.description,
                "amount": val,
                "time": m.created_at.strftime("%H:%M") if m.created_at else "",
            })
    return {
        "session": {
            "id": sess.id,
            "opened_by": sess.opened_by,
            "opened_at": sess.opened_at.strftime("%d/%m/%Y %H:%M") if sess.opened_at else "",
            "opening_balance": float(sess.opening_balance or 0),
            "status": sess.status,
            "notes": sess.notes or "",
        } if sess else None,
        "totals": totals,
        "movements": movements,
        "history": [
            {
                "id": h.id,
                "opened_by": h.opened_by,
                "opened_at": h.opened_at.strftime("%d/%m/%Y %H:%M") if h.opened_at else "",
                "closed_at": h.closed_at.strftime("%d/%m/%Y %H:%M") if h.closed_at else "",
                "opening_balance": float(h.opening_balance or 0),
                "closing_balance": float(h.closing_balance or 0),
                "notes": h.notes or "",
            }
            for h in history
        ],
    }


@router.get("/cash")
def get_cash_register(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    return _build_cash_summary(db, current_user.tenant_id)


@router.post("/cash/open", status_code=status.HTTP_201_CREATED)
def open_cash_register(
    payload: CashOpenIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    existing = (
        db.query(CashRegisterSession)
        .filter(CashRegisterSession.tenant_id == current_user.tenant_id, CashRegisterSession.status == "aberto")
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Já existe um caixa aberto. Feche-o antes de abrir um novo turno.")
    sess = CashRegisterSession(
        tenant_id=current_user.tenant_id,
        opened_by=current_user.name,
        opening_balance=Decimal(str(payload.opening_balance or 0)),
        status="aberto",
        notes=(payload.notes or "").strip(),
    )
    db.add(sess)
    db.commit()
    return _build_cash_summary(db, current_user.tenant_id)


@router.post("/cash/move", status_code=status.HTTP_201_CREATED)
def add_cash_movement(
    payload: CashMoveIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    sess = (
        db.query(CashRegisterSession)
        .filter(CashRegisterSession.tenant_id == current_user.tenant_id, CashRegisterSession.status == "aberto")
        .first()
    )
    if not sess:
        raise HTTPException(status_code=400, detail="Abra o caixa antes de registrar movimentações.")
    mv = CashMovement(
        tenant_id=current_user.tenant_id,
        session_id=sess.id,
        kind=payload.kind if payload.kind in ("entrada", "saida", "sangria", "suprimento") else "entrada",
        payment_method=payload.payment_method or "PIX",
        description=payload.description.strip(),
        amount=Decimal(str(abs(payload.amount))),
    )
    db.add(mv)
    db.commit()
    return _build_cash_summary(db, current_user.tenant_id)


@router.post("/cash/close")
def close_cash_register(
    payload: CashCloseIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    sess = (
        db.query(CashRegisterSession)
        .filter(CashRegisterSession.tenant_id == current_user.tenant_id, CashRegisterSession.status == "aberto")
        .first()
    )
    if not sess:
        raise HTTPException(status_code=400, detail="Nenhum caixa aberto encontrado.")
    summary = _build_cash_summary(db, current_user.tenant_id)
    sess.closing_balance = Decimal(str(summary["totals"]["saldo_atual"]))
    sess.closed_at = datetime.now(timezone.utc)
    sess.status = "fechado"
    if payload.notes:
        sess.notes = payload.notes.strip()
    db.commit()
    return _build_cash_summary(db, current_user.tenant_id)


# ================= ETAPA 4: CONTAS & MENSALIDADES RECORRENTES =================
class RecurringIn(BaseModel):
    title: str
    type: str = "INCOME"  # INCOME, EXPENSE
    category: str = "Mensalidade"
    customer_name: Optional[str] = ""
    amount: float
    due_day: int = 10
    payment_method: str = "PIX"
    status: str = "ativo"


def _serialize_recurring(r: RecurringEntry):
    return {
        "id": r.id,
        "title": r.title,
        "type": r.type,
        "category": r.category,
        "customer_name": r.customer_name or "",
        "amount": float(r.amount or 0),
        "due_day": r.due_day,
        "payment_method": r.payment_method,
        "status": r.status,
        "last_generated_month": r.last_generated_month or "",
    }


@router.get("/recurring")
def list_recurring(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rows = db.query(RecurringEntry).filter(RecurringEntry.tenant_id == current_user.tenant_id).order_by(RecurringEntry.due_day.asc()).all()
    return [_serialize_recurring(r) for r in rows]


@router.post("/recurring", status_code=status.HTTP_201_CREATED)
def create_recurring(
    payload: RecurringIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = RecurringEntry(
        tenant_id=current_user.tenant_id,
        title=payload.title.strip(),
        type="EXPENSE" if payload.type.upper() == "EXPENSE" else "INCOME",
        category=payload.category.strip() or "Mensalidade",
        customer_name=(payload.customer_name or "").strip(),
        amount=Decimal(str(abs(payload.amount))),
        due_day=max(1, min(28, int(payload.due_day))),
        payment_method=payload.payment_method or "PIX",
        status=payload.status or "ativo",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize_recurring(item)


@router.post("/recurring/{entry_id}/generate")
def generate_recurring_transaction(
    entry_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = db.query(RecurringEntry).filter(RecurringEntry.id == entry_id, RecurringEntry.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Recorrência não encontrada")
    today = date.today()
    month_key = today.strftime("%Y-%m")
    due_dt = date(today.year, today.month, max(1, min(28, item.due_day)))
    trx = Transaction(
        tenant_id=current_user.tenant_id,
        type=item.type,
        category=item.category,
        amount=item.amount,
        due_date=due_dt,
        payment_date=None,
        status="PENDING",
        payment_method=item.payment_method or "PIX",
        notes=f"Recorrente ({month_key}) · {item.title}" + (f" · {item.customer_name}" if item.customer_name else ""),
    )
    db.add(trx)
    item.last_generated_month = month_key
    db.commit()
    db.refresh(item)
    return {"recurring": _serialize_recurring(item), "transaction_id": trx.id}


@router.delete("/recurring/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recurring(
    entry_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = db.query(RecurringEntry).filter(RecurringEntry.id == entry_id, RecurringEntry.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Recorrência não encontrada")
    db.delete(item)
    db.commit()
    return None


# ================= ETAPA 5: CONTROLE DE PACOTES / SESSÕES =================
class PackageIn(BaseModel):
    customer_name: str
    service_name: str
    total_sessions: int = 10
    used_sessions: int = 0
    total_price: float = 0.0
    expires_at: Optional[str] = ""
    notes: Optional[str] = ""


class PackageConsumeIn(BaseModel):
    delta: int = 1


def _serialize_package(p: ClientPackage):
    remaining = max(0, int(p.total_sessions) - int(p.used_sessions))
    return {
        "id": p.id,
        "customer_name": p.customer_name,
        "service_name": p.service_name,
        "total_sessions": p.total_sessions,
        "used_sessions": p.used_sessions,
        "remaining_sessions": remaining,
        "total_price": float(p.total_price or 0),
        "expires_at": p.expires_at or "",
        "status": "concluido" if remaining == 0 else p.status,
        "notes": p.notes or "",
    }


@router.get("/packages")
def list_packages(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(ClientPackage).filter(ClientPackage.tenant_id == current_user.tenant_id).order_by(ClientPackage.created_at.desc()).all()
    return [_serialize_package(r) for r in rows]


@router.post("/packages", status_code=status.HTTP_201_CREATED)
def create_package(
    payload: PackageIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total = max(1, int(payload.total_sessions))
    used = max(0, min(total, int(payload.used_sessions)))
    item = ClientPackage(
        tenant_id=current_user.tenant_id,
        customer_name=payload.customer_name.strip(),
        service_name=payload.service_name.strip(),
        total_sessions=total,
        used_sessions=used,
        total_price=Decimal(str(payload.total_price or 0)),
        expires_at=(payload.expires_at or "").strip(),
        status="concluido" if used >= total else "ativo",
        notes=(payload.notes or "").strip(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize_package(item)


@router.patch("/packages/{pkg_id}/consume")
def consume_package_session(
    pkg_id: str,
    payload: PackageConsumeIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(ClientPackage).filter(ClientPackage.id == pkg_id, ClientPackage.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Pacote não encontrado")
    item.used_sessions = max(0, min(item.total_sessions, item.used_sessions + payload.delta))
    item.status = "concluido" if item.used_sessions >= item.total_sessions else "ativo"
    db.commit()
    db.refresh(item)
    return _serialize_package(item)


@router.delete("/packages/{pkg_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_package(
    pkg_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = db.query(ClientPackage).filter(ClientPackage.id == pkg_id, ClientPackage.tenant_id == current_user.tenant_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Pacote não encontrado")
    db.delete(item)
    db.commit()
    return None


# ================= BOOTSTRAP CONSOLIDADO (15 REQUESTS -> 1 ÚNICO REQUEST) =================
@router.get("/bootstrap")
def get_system_bootstrap(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tid = current_user.tenant_id
    is_admin = current_user.role == "ADMIN"

    tenant = db.query(Tenant).filter(Tenant.id == tid).first()
    customers_rows = db.query(Customer).filter(Customer.tenant_id == tid).order_by(Customer.name.asc()).all()
    services_rows = db.query(Service).filter(Service.tenant_id == tid).order_by(Service.name.asc()).all()
    appts_rows = (
        db.query(Appointment)
        .options(joinedload(Appointment.customer), joinedload(Appointment.service))
        .filter(Appointment.tenant_id == tid)
        .order_by(Appointment.start_time.desc())
        .all()
    )
    team_rows = db.query(TeamMember).filter(TeamMember.tenant_id == tid).order_by(TeamMember.created_at.asc()).all()
    sup_rows = db.query(Supplier).filter(Supplier.tenant_id == tid).order_by(Supplier.created_at.asc()).all()
    queue_rows = db.query(QueueItem).filter(QueueItem.tenant_id == tid).order_by(QueueItem.position.asc()).all()
    wa_rows = db.query(WhatsAppReminder).filter(WhatsAppReminder.tenant_id == tid).order_by(WhatsAppReminder.created_at.asc()).all()
    quote_rows = db.query(Quote).filter(Quote.tenant_id == tid).order_by(Quote.created_at.desc()).all()
    inv_rows = db.query(InventoryItem).filter(InventoryItem.tenant_id == tid).order_by(InventoryItem.name.asc()).all()
    pkg_rows = db.query(ClientPackage).filter(ClientPackage.tenant_id == tid).order_by(ClientPackage.created_at.desc()).all()

    # Retenção calculada em memória sem query extra (zero N+1!)
    last_appt_by_customer = {}
    for a in appts_rows:
        if a.status != "CANCELLED" and a.customer_id not in last_appt_by_customer:
            last_appt_by_customer[a.customer_id] = a
    now = datetime.now()
    retention_list = []
    for c in customers_rows:
        last_a = last_appt_by_customer.get(c.id)
        if not last_a:
            retention_list.append({
                "id": c.id, "customer": c.name, "phone": c.phone or "",
                "category": "inativo", "label": "Sem agendamento recente", "days_since": 30,
                "last_service": "Primeiro retorno / Reativação", "last_date": "—",
                "suggested_message": f"Olá {c.name.split()[0]}, tudo bem? Faz tempo que não conversamos! Gostaria de agendar um novo horário conosco esta semana?",
            })
        else:
            delta_days = (now.date() - last_a.start_time.date()).days
            srv_name = last_a.service.name if last_a.service else "Atendimento"
            if delta_days >= 30:
                retention_list.append({
                    "id": c.id, "customer": c.name, "phone": c.phone or "",
                    "category": "inativo", "label": f"Inativo há {delta_days} dias", "days_since": delta_days,
                    "last_service": srv_name, "last_date": last_a.start_time.strftime("%d/%m/%Y"),
                    "suggested_message": f"Olá {c.name.split()[0]}, tudo bem? Já faz {delta_days} dias desde seu último atendimento ({srv_name}). Temos horários livres esta semana, deseja agendar seu retorno?",
                })
            else:
                retention_list.append({
                    "id": c.id, "customer": c.name, "phone": c.phone or "",
                    "category": "pos_venda", "label": "Pós-venda / Acompanhamento", "days_since": max(0, delta_days),
                    "last_service": srv_name, "last_date": last_a.start_time.strftime("%d/%m/%Y"),
                    "suggested_message": f"Olá {c.name.split()[0]}! Passando para saber como foi sua experiência no serviço de {srv_name}. Estamos à disposição sempre que precisar!",
                })

    payload = {
        "enabled_modules": __import__("app.core.modules", fromlist=["get_enabled_modules"]).get_enabled_modules(),
        "me": {
            "id": current_user.id,
            "name": current_user.name,
            "email": current_user.email,
            "role": current_user.role,
            "tenant": {
                "id": tenant.id if tenant else None,
                "name": tenant.name if tenant else None,
                "slug": tenant.slug if tenant else None,
            },
        },
        "customers": [
            {"id": c.id, "name": c.name, "phone": c.phone or "", "email": c.email or "", "document": c.document or "", "notes": c.notes or ""}
            for c in customers_rows
        ],
        "services": [
            {"id": s.id, "name": s.name, "description": s.description or "", "duration_minutes": s.duration_minutes or 45, "price": float(s.price or 0), "is_active": s.is_active}
            for s in services_rows
        ],
        "appointments": [
            {
                "id": a.id,
                "start_time": a.start_time.isoformat() if a.start_time else None,
                "end_time": a.end_time.isoformat() if a.end_time else None,
                "status": a.status,
                "notes": a.notes or "",
                "customer": {"id": a.customer.id, "name": a.customer.name} if a.customer else None,
                "service": {"id": a.service.id, "name": a.service.name, "duration_minutes": a.service.duration_minutes, "price": float(a.service.price or 0)} if a.service else None,
            }
            for a in appts_rows
        ],
        "team": [
            {
                "id": r.id, "name": r.name, "role": r.role, "phone": r.phone or "", "email": r.email or "",
                "commission": r.commission if is_admin else 0, "services_count": r.services_count,
                "commission_total": float(r.commission_total or 0) if is_admin else 0.0, "status": r.status,
            }
            for r in team_rows
        ],
        "suppliers": [
            {"id": r.id, "name": r.name, "category": r.category, "contact": r.contact or "", "phone": r.phone or "", "paymentTerms": r.payment_terms or "A Combinar", "status": r.status}
            for r in sup_rows
        ],
        "queue": [
            {"id": r.id, "position": r.position, "customer": r.customer, "service": r.service, "staff": r.staff or "A definir", "time": r.time or "", "arrival": r.arrival or "", "status": r.status}
            for r in queue_rows
        ],
        "whatsapp": [
            {"id": r.id, "customer": r.customer, "phone": r.phone, "service": r.service, "date": r.date_label or "Hoje", "time": r.time or "14:00", "status": r.status}
            for r in wa_rows
        ],
        "quotes": [_serialize_quote(q) for q in quote_rows],
        "inventory": [_serialize_inventory(i) for i in inv_rows],
        "retention": retention_list,
        "packages": [_serialize_package(p) for p in pkg_rows],
        "service_orders": [
            _serialize_service_order(so)
            for so in db.query(ServiceOrder).filter(ServiceOrder.tenant_id == tid).order_by(ServiceOrder.created_at.desc()).all()
        ],
        "schedule_blocks": [
            _serialize_schedule_block(sb)
            for sb in db.query(ScheduleBlock).filter(ScheduleBlock.tenant_id == tid).order_by(ScheduleBlock.block_date.asc(), ScheduleBlock.start_time.asc()).all()
        ],
    }

    if is_admin:
        trx_rows = db.query(Transaction).filter(Transaction.tenant_id == tid).order_by(Transaction.due_date.desc()).all()
        goal = db.query(MonthlyGoal).filter(MonthlyGoal.tenant_id == tid).first()
        rec_rows = db.query(RecurringEntry).filter(RecurringEntry.tenant_id == tid).order_by(RecurringEntry.due_day.asc()).all()
        payload["financial"] = [
            {
                "id": t.id, "type": t.type, "category": t.category, "amount": float(t.amount or 0),
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "payment_date": t.payment_date.isoformat() if t.payment_date else None,
                "status": t.status, "payment_method": t.payment_method or "PIX", "notes": t.notes or "",
            }
            for t in trx_rows
        ]
        payload["goal"] = {
            "targetRevenue": float(goal.target_revenue) if goal else 25000.0,
            "targetAppts": goal.target_appts if goal else 150,
            "workDays": goal.work_days if goal else 22,
        }
        payload["cash"] = _build_cash_summary(db, tid)
        payload["recurring"] = [_serialize_recurring(r) for r in rec_rows]
        cat_rows = db.query(FinancialCategory).filter(FinancialCategory.tenant_id == tid).order_by(FinancialCategory.name.asc()).all()
        payload["categories"] = [
            {"id": c.id, "name": c.name, "type": c.type, "cost_center": c.cost_center}
            for c in cat_rows
        ]

    nps_rows = db.query(NpsReview).filter(NpsReview.tenant_id == tid).order_by(NpsReview.created_at.desc()).all()
    payload["nps"] = {
        "count": len(nps_rows),
        "average": round(sum(r.score for r in nps_rows) / len(nps_rows), 1) if nps_rows else 0.0,
        "reviews": [
            {
                "id": r.id,
                "customer_name": r.customer_name,
                "service_name": r.service_name or "",
                "score": r.score,
                "comment": r.comment or "",
                "created_at": r.created_at.strftime("%d/%m/%Y") if r.created_at else "",
            }
            for r in nps_rows[:30]
        ],
    }

    return payload


# ================= FASE 1: FICHA 360° DO CLIENTE + NPS =================
@router.get("/customers/{customer_id}/history")
def get_customer_360_history(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tid = current_user.tenant_id
    cust = db.query(Customer).filter(Customer.id == customer_id, Customer.tenant_id == tid).first()
    if not cust:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")

    appts = (
        db.query(Appointment)
        .options(joinedload(Appointment.service))
        .filter(Appointment.tenant_id == tid, Appointment.customer_id == cust.id)
        .order_by(Appointment.start_time.desc())
        .all()
    )
    cname_low = (cust.name or "").strip().lower()
    quotes_all = db.query(Quote).filter(Quote.tenant_id == tid).order_by(Quote.created_at.desc()).all()
    cust_quotes = [q for q in quotes_all if (q.customer_name or "").strip().lower() == cname_low]

    pkgs_all = db.query(ClientPackage).filter(ClientPackage.tenant_id == tid).order_by(ClientPackage.created_at.desc()).all()
    cust_pkgs = [p for p in pkgs_all if (p.customer_name or "").strip().lower() == cname_low]

    nps_rows = (
        db.query(NpsReview)
        .filter(NpsReview.tenant_id == tid)
        .order_by(NpsReview.created_at.desc())
        .all()
    )
    cust_nps = [r for r in nps_rows if r.customer_id == cust.id or (r.customer_name or "").strip().lower() == cname_low]

    trxs = []
    total_paid = 0.0
    if current_user.role == "ADMIN":
        trx_rows = (
            db.query(Transaction)
            .filter(Transaction.tenant_id == tid, Transaction.customer_id == cust.id)
            .order_by(Transaction.due_date.desc())
            .all()
        )
        for t in trx_rows:
            if t.type == "INCOME" and t.status == "PAID":
                total_paid += float(t.amount or 0)
            trxs.append({
                "id": t.id,
                "category": t.category,
                "amount": float(t.amount or 0),
                "due_date": t.due_date.strftime("%d/%m/%Y") if t.due_date else "",
                "status": t.status,
                "payment_method": t.payment_method or "PIX",
            })

    return {
        "customer": {
            "id": cust.id,
            "name": cust.name,
            "phone": cust.phone or "",
            "email": cust.email or "",
            "document": cust.document or "",
            "notes": cust.notes or "",
        },
        "summary": {
            "appointments_count": len(appts),
            "quotes_count": len(cust_quotes),
            "active_packages": sum(1 for p in cust_pkgs if p.used_sessions < p.total_sessions),
            "total_paid": total_paid,
            "nps_average": round(sum(r.score for r in cust_nps) / len(cust_nps), 1) if cust_nps else None,
        },
        "appointments": [
            {
                "id": a.id,
                "date": a.start_time.strftime("%d/%m/%Y %H:%M") if a.start_time else "",
                "service": a.service.name if a.service else "Atendimento",
                "price": float(a.service.price or 0) if a.service else 0.0,
                "status": a.status,
                "notes": a.notes or "",
            }
            for a in appts[:20]
        ],
        "quotes": [_serialize_quote(q) for q in cust_quotes[:10]],
        "packages": [_serialize_package(p) for p in cust_pkgs[:10]],
        "transactions": trxs[:15],
        "reviews": [
            {
                "id": r.id,
                "service_name": r.service_name or "",
                "score": r.score,
                "comment": r.comment or "",
                "created_at": r.created_at.strftime("%d/%m/%Y") if r.created_at else "",
            }
            for r in cust_nps[:10]
        ],
    }


@router.get("/nps")
def list_nps_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(NpsReview).filter(NpsReview.tenant_id == current_user.tenant_id).order_by(NpsReview.created_at.desc()).all()
    return {
        "count": len(rows),
        "average": round(sum(r.score for r in rows) / len(rows), 1) if rows else 0.0,
        "reviews": [
            {
                "id": r.id,
                "customer_name": r.customer_name,
                "service_name": r.service_name or "",
                "score": r.score,
                "comment": r.comment or "",
                "created_at": r.created_at.strftime("%d/%m/%Y") if r.created_at else "",
            }
            for r in rows[:50]
        ],
    }


# ================= FASE 2: FECHAMENTO DE COMISSÕES, IMPORTAR EXTRATO CSV & CATEGORIAS =================
@router.post("/team/{member_id}/close-commission")
def close_member_commission(
    member_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    member = db.query(TeamMember).filter(TeamMember.id == member_id, TeamMember.tenant_id == current_user.tenant_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Colaborador não encontrado")
    amount = float(member.commission_total or 0)
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Não há valor de comissão pendente para lançar.")
    today = date.today()
    trx = Transaction(
        tenant_id=current_user.tenant_id,
        type="EXPENSE",
        category="Comissões",
        amount=Decimal(str(round(amount, 2))),
        due_date=today,
        payment_date=today,
        status="PAID",
        payment_method="PIX",
        notes=f"Fechamento de comissão ({today.strftime('%m/%Y')}) · {member.name} ({member.role})",
    )
    db.add(trx)
    db.commit()
    db.refresh(trx)
    return {"transaction_id": trx.id, "member_name": member.name, "amount": amount}


class ImportCsvRowIn(BaseModel):
    date: str  # YYYY-MM-DD
    description: str
    amount: float
    type: str = "INCOME"  # INCOME or EXPENSE
    category: str = "Extrato Bancário"
    payment_method: str = "PIX"


class ImportCsvBatchIn(BaseModel):
    rows: List[ImportCsvRowIn]


@router.post("/financial/import-csv", status_code=status.HTTP_201_CREATED)
def import_financial_csv(
    payload: ImportCsvBatchIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    imported = 0
    for row in payload.rows[:200]:
        val = abs(float(row.amount or 0))
        if val <= 0:
            continue
        try:
            dt = date.fromisoformat(row.date[:10])
        except Exception:
            dt = date.today()
        trx = Transaction(
            tenant_id=current_user.tenant_id,
            type="EXPENSE" if row.type.upper() == "EXPENSE" else "INCOME",
            category=(row.category or "Extrato Bancário").strip()[:100],
            amount=Decimal(str(round(val, 2))),
            due_date=dt,
            payment_date=dt,
            status="PAID",
            payment_method=(row.payment_method or "PIX").upper()[:30],
            notes=f"Importado CSV · {(row.description or '').strip()[:180]}",
        )
        db.add(trx)
        imported += 1
    db.commit()
    return {"imported_count": imported}


class CategoryIn(BaseModel):
    name: str
    type: str = "EXPENSE"
    cost_center: str = "Operacional"


@router.get("/categories")
def list_financial_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rows = db.query(FinancialCategory).filter(FinancialCategory.tenant_id == current_user.tenant_id).order_by(FinancialCategory.name.asc()).all()
    return [{"id": c.id, "name": c.name, "type": c.type, "cost_center": c.cost_center} for c in rows]


@router.post("/categories", status_code=status.HTTP_201_CREATED)
def create_financial_category(
    payload: CategoryIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    cat = FinancialCategory(
        tenant_id=current_user.tenant_id,
        name=payload.name.strip(),
        type="INCOME" if payload.type.upper() == "INCOME" else "EXPENSE",
        cost_center=(payload.cost_center or "Operacional").strip(),
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return {"id": cat.id, "name": cat.name, "type": cat.type, "cost_center": cat.cost_center}


@router.delete("/categories/{cat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_financial_category(
    cat_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    cat = db.query(FinancialCategory).filter(FinancialCategory.id == cat_id, FinancialCategory.tenant_id == current_user.tenant_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    db.delete(cat)
    db.commit()
    return None


# ================= BLOCO B: IMPORTAR XML NF-e, CURVA ABC & ORDENS DE COMPRA =================
class NfeXmlImportIn(BaseModel):
    xml_content: str
    create_payable: bool = True


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _find_child_text(elem, tag_name: str, default: str = "") -> str:
    if elem is None:
        return default
    for child in elem.iter():
        if _strip_ns(child.tag) == tag_name and child.text:
            return child.text.strip()
    return default


@router.post("/inventory/import-nfe-xml", status_code=status.HTTP_201_CREATED)
def import_nfe_xml_to_inventory(
    payload: NfeXmlImportIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    raw_xml = (payload.xml_content or "").strip()
    if not raw_xml:
        raise HTTPException(status_code=400, detail="Conteúdo XML vazio.")
    try:
        root = ET.fromstring(raw_xml)
    except Exception:
        raise HTTPException(status_code=400, detail="Arquivo XML inválido ou malformado.")

    tid = current_user.tenant_id
    emit_el = next((el for el in root.iter() if _strip_ns(el.tag) == "emit"), None)
    supplier_name = _find_child_text(emit_el, "xNome", "Fornecedor NF-e")
    nfe_num = _find_child_text(root, "nNF", "S/N")

    dets = [el for el in root.iter() if _strip_ns(el.tag) == "det"]
    if not dets:
        raise HTTPException(status_code=400, detail="Nenhum item (<det><prod>) encontrado no XML.")

    processed = 0
    total_computed = 0.0
    for det in dets[:150]:
        prod = next((el for el in det.iter() if _strip_ns(el.tag) == "prod"), None)
        if prod is None:
            continue
        name = _find_child_text(prod, "xProd", "Item NF-e")[:175]
        sku = _find_child_text(prod, "cProd", "")[:55]
        unit = (_find_child_text(prod, "uCom", "un") or "un")[:18]
        try:
            qty = max(1, int(round(float(_find_child_text(prod, "qCom", "1").replace(",", ".")))))
        except Exception:
            qty = 1
        try:
            unit_cost = abs(float(_find_child_text(prod, "vUnCom", "0").replace(",", ".")))
        except Exception:
            unit_cost = 0.0

        total_computed += qty * unit_cost

        existing = None
        if sku:
            existing = db.query(InventoryItem).filter(InventoryItem.tenant_id == tid, InventoryItem.sku == sku).first()
        if not existing:
            existing = db.query(InventoryItem).filter(InventoryItem.tenant_id == tid, InventoryItem.name.ilike(name)).first()

        if existing:
            existing.quantity = int(existing.quantity or 0) + qty
            if unit_cost > 0:
                existing.unit_cost = Decimal(str(round(unit_cost, 2)))
            if supplier_name:
                existing.supplier_name = supplier_name[:155]
            existing.updated_at = datetime.now(timezone.utc)
        else:
            db.add(InventoryItem(
                tenant_id=tid,
                name=name,
                sku=sku,
                category="Entrada NF-e",
                unit=unit,
                quantity=qty,
                min_quantity=5,
                unit_cost=Decimal(str(round(unit_cost, 2))),
                supplier_name=supplier_name[:155],
                status="ativo",
            ))
        processed += 1

    vnf_text = _find_child_text(root, "vNF", "")
    try:
        invoice_total = float(vnf_text.replace(",", ".")) if vnf_text else round(total_computed, 2)
    except Exception:
        invoice_total = round(total_computed, 2)

    trx_id = None
    if payload.create_payable and invoice_total > 0:
        trx = Transaction(
            tenant_id=tid,
            type="EXPENSE",
            category="Compras / Estoque",
            amount=Decimal(str(round(invoice_total, 2))),
            due_date=date.today() + timedelta(days=30),
            payment_date=None,
            status="PENDING",
            payment_method="BOLETO",
            notes=f"NF-e #{nfe_num} · {supplier_name} ({processed} item(ns) no estoque)",
        )
        db.add(trx)
        db.flush()
        trx_id = trx.id

    db.commit()
    return {
        "supplier": supplier_name,
        "invoice_number": nfe_num,
        "items_processed": processed,
        "total_amount": round(invoice_total, 2),
        "transaction_id": trx_id,
    }


@router.get("/inventory/abc")
def get_inventory_abc_curve(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(InventoryItem).filter(InventoryItem.tenant_id == current_user.tenant_id).all()
    enriched = []
    grand_total = 0.0
    for r in rows:
        val = round(float(r.quantity or 0) * float(r.unit_cost or 0), 2)
        grand_total += val
        enriched.append({
            "id": r.id,
            "name": r.name,
            "sku": r.sku or "",
            "category": r.category or "Insumos",
            "quantity": r.quantity,
            "unit": r.unit,
            "unit_cost": float(r.unit_cost or 0),
            "stock_value": val,
        })
    enriched.sort(key=lambda x: x["stock_value"], reverse=True)
    cum = 0.0
    counts = {"A": 0, "B": 0, "C": 0}
    for item in enriched:
        share = (item["stock_value"] / grand_total * 100.0) if grand_total > 0 else 0.0
        cum += share
        if cum <= 80.0 or counts["A"] == 0:
            cls = "A"
        elif cum <= 95.0:
            cls = "B"
        else:
            cls = "C"
        counts[cls] += 1
        item["share_pct"] = round(share, 1)
        item["cumulative_pct"] = round(min(100.0, cum), 1)
        item["abc_class"] = cls
    return {"total_stock_value": round(grand_total, 2), "counts": counts, "items": enriched}


class PurchaseOrderItemIn(BaseModel):
    name: str
    qty: int = 1
    unit: str = "un"
    unit_cost: float = 0.0
    batch: Optional[str] = ""
    expires_at: Optional[str] = ""


class PurchaseOrderIn(BaseModel):
    supplier_name: str
    expected_date: Optional[str] = ""
    notes: Optional[str] = ""
    items: List[PurchaseOrderItemIn]


def _serialize_po(po: PurchaseOrder):
    try:
        items = json.loads(po.items_json or "[]")
    except Exception:
        items = []
    return {
        "id": po.id,
        "code": po.code,
        "supplier_name": po.supplier_name,
        "items": items,
        "total_amount": float(po.total_amount or 0),
        "expected_date": po.expected_date or "",
        "status": po.status,
        "notes": po.notes or "",
        "created_at": po.created_at.strftime("%d/%m/%Y") if po.created_at else "",
    }


@router.get("/purchase-orders")
def list_purchase_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rows = db.query(PurchaseOrder).filter(PurchaseOrder.tenant_id == current_user.tenant_id).order_by(PurchaseOrder.created_at.desc()).all()
    return [_serialize_po(r) for r in rows]


@router.post("/purchase-orders", status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: PurchaseOrderIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Adicione pelo menos um item na ordem de compra.")
    count = db.query(PurchaseOrder).filter(PurchaseOrder.tenant_id == current_user.tenant_id).count()
    code = f"OC-{count + 1:03d}"
    items_dicts = [i.model_dump() for i in payload.items if i.name.strip()]
    total = round(sum(int(i["qty"]) * float(i["unit_cost"]) for i in items_dicts), 2)
    po = PurchaseOrder(
        tenant_id=current_user.tenant_id,
        code=code,
        supplier_name=payload.supplier_name.strip(),
        items_json=json.dumps(items_dicts, ensure_ascii=False),
        total_amount=Decimal(str(total)),
        expected_date=(payload.expected_date or "").strip(),
        status="pendente",
        notes=(payload.notes or "").strip(),
    )
    db.add(po)
    db.commit()
    db.refresh(po)
    return _serialize_po(po)


@router.post("/purchase-orders/{po_id}/receive")
def receive_purchase_order(
    po_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    tid = current_user.tenant_id
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id, PurchaseOrder.tenant_id == tid).first()
    if not po:
        raise HTTPException(status_code=404, detail="Ordem de compra não encontrada")
    if po.status == "recebida":
        return {"purchase_order": _serialize_po(po), "already_received": True}

    items = json.loads(po.items_json or "[]")
    for it in items:
        name = (it.get("name") or "").strip()
        qty = max(1, int(it.get("qty") or 1))
        unit_cost = float(it.get("unit_cost") or 0)
        unit = (it.get("unit") or "un").strip()
        existing = db.query(InventoryItem).filter(InventoryItem.tenant_id == tid, InventoryItem.name.ilike(name)).first()
        if existing:
            existing.quantity = int(existing.quantity or 0) + qty
            if unit_cost > 0:
                existing.unit_cost = Decimal(str(round(unit_cost, 2)))
            existing.updated_at = datetime.now(timezone.utc)
        else:
            db.add(InventoryItem(
                tenant_id=tid, name=name, category="Ordem de Compra", unit=unit,
                quantity=qty, min_quantity=5, unit_cost=Decimal(str(round(unit_cost, 2))),
                supplier_name=po.supplier_name, status="ativo",
            ))

    if float(po.total_amount or 0) > 0:
        db.add(Transaction(
            tenant_id=tid,
            type="EXPENSE",
            category="Compras / Estoque",
            amount=po.total_amount,
            due_date=date.today() + timedelta(days=30),
            payment_date=None,
            status="PENDING",
            payment_method="BOLETO",
            notes=f"{po.code} · {po.supplier_name}",
        ))
    po.status = "recebida"
    db.commit()
    db.refresh(po)
    return {"purchase_order": _serialize_po(po), "already_received": False}


@router.delete("/purchase-orders/{po_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_purchase_order(
    po_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id, PurchaseOrder.tenant_id == current_user.tenant_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Ordem de compra não encontrada")
    db.add(AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        user_name=current_user.name,
        action="DELETE",
        entity="Ordem de Compra",
        details=f"Excluiu ordem {po.code} ({po.supplier_name})",
    ))
    db.delete(po)
    db.commit()
    return None


# ================= BLOCO D: AUDITORIA GLOBAL & BACKUP LGPD (.ZIP) =================
@router.get("/audit-logs")
def list_audit_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rows = (
        db.query(AuditLog)
        .filter(AuditLog.tenant_id == current_user.tenant_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": r.id,
            "user_name": r.user_name,
            "action": r.action,
            "entity": r.entity,
            "details": r.details or "",
            "created_at": r.created_at.strftime("%d/%m/%Y %H:%M") if r.created_at else "",
        }
        for r in rows
    ]


@router.get("/backup-export")
def export_lgpd_backup_zip(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    tid = current_user.tenant_id
    today_str = date.today().isoformat()

    def _csv(headers, rows_list):
        lines = [";".join(headers)]
        for row in rows_list:
            lines.append(";".join(str(v if v is not None else "").replace(";", ",").replace("\n", " ") for v in row))
        return ("\ufeff" + "\n".join(lines)).encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        custs = db.query(Customer).filter(Customer.tenant_id == tid).all()
        zf.writestr("clientes.csv", _csv(["Nome", "Telefone", "Email", "Documento", "Observacoes"], [[c.name, c.phone, c.email, c.document, c.notes] for c in custs]))

        srvs = db.query(Service).filter(Service.tenant_id == tid).all()
        zf.writestr("servicos.csv", _csv(["Nome", "Duracao_Min", "Preco", "Ativo"], [[s.name, s.duration_minutes, s.price, s.is_active] for s in srvs]))

        trxs = db.query(Transaction).filter(Transaction.tenant_id == tid).all()
        zf.writestr("financeiro.csv", _csv(["Tipo", "Categoria", "Valor", "Vencimento", "Status", "Forma", "Notas"], [[t.type, t.category, t.amount, t.due_date, t.status, t.payment_method, t.notes] for t in trxs]))

        invs = db.query(InventoryItem).filter(InventoryItem.tenant_id == tid).all()
        zf.writestr("estoque.csv", _csv(["Item", "SKU", "Categoria", "Qtd", "Minimo", "Unidade", "Custo", "Fornecedor"], [[i.name, i.sku, i.category, i.quantity, i.min_quantity, i.unit, i.unit_cost, i.supplier_name] for i in invs]))

        quos = db.query(Quote).filter(Quote.tenant_id == tid).all()
        zf.writestr("orcamentos.csv", _csv(["Codigo", "Cliente", "Titulo", "Status", "Total", "Validade"], [[q.code, q.customer_name, q.title, q.status, q.total_amount, q.valid_until] for q in quos]))

        fiscs = db.query(FiscalInvoice).filter(FiscalInvoice.tenant_id == tid).all()
        zf.writestr("notas_fiscais.csv", _csv(["Tipo", "Numero", "Chave", "Cliente", "Status", "Valor", "Tributo"], [[f.doc_type, f.number, f.access_key, f.customer_name, f.status, f.total_amount, f.estimated_tax_amount] for f in fiscs]))

        auds = db.query(AuditLog).filter(AuditLog.tenant_id == tid).order_by(AuditLog.created_at.desc()).limit(200).all()
        zf.writestr("auditoria.csv", _csv(["Data", "Usuario", "Acao", "Entidade", "Detalhes"], [[a.created_at, a.user_name, a.action, a.entity, a.details] for a in auds]))

    db.add(AuditLog(
        tenant_id=tid,
        user_id=current_user.id,
        user_name=current_user.name,
        action="BACKUP",
        entity="Backup LGPD",
        details=f"Exportou backup completo da base ({today_str})",
    ))
    db.commit()

    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="backup_lgpd_{today_str}.zip"'},
    )


# ================= ORDEM DE SERVIÇO (OS) COM ASSINATURA DIGITAL =================
class ServiceOrderIn(BaseModel):
    customer_name: str
    customer_phone: Optional[str] = ""
    equipment_subject: str
    defect_reported: Optional[str] = ""
    work_performed: Optional[str] = ""
    parts_used: Optional[str] = ""
    technician_name: Optional[str] = ""
    total_amount: float = 0.0
    status: str = "aberta"
    launch_financial: Optional[bool] = False


class ServiceOrderSignIn(BaseModel):
    signature_data: str
    signed_by: str


def _serialize_service_order(so: ServiceOrder) -> dict:
    return {
        "id": so.id,
        "code": so.code,
        "customer_name": so.customer_name,
        "customer_phone": so.customer_phone or "",
        "equipment_subject": so.equipment_subject,
        "defect_reported": so.defect_reported or "",
        "work_performed": so.work_performed or "",
        "parts_used": so.parts_used or "",
        "technician_name": so.technician_name or "",
        "total_amount": float(so.total_amount or 0),
        "status": so.status,
        "signature_data": so.signature_data or "",
        "signed_by": so.signed_by or "",
        "signed_at": so.signed_at.strftime("%d/%m/%Y %H:%M") if so.signed_at else "",
        "created_at": so.created_at.strftime("%d/%m/%Y") if so.created_at else "",
    }


@router.get("/service-orders")
def list_service_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(ServiceOrder)
        .filter(ServiceOrder.tenant_id == current_user.tenant_id)
        .order_by(ServiceOrder.created_at.desc())
        .all()
    )
    return [_serialize_service_order(r) for r in rows]


@router.post("/service-orders", status_code=status.HTTP_201_CREATED)
def create_service_order(
    payload: ServiceOrderIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tid = current_user.tenant_id
    count = db.query(ServiceOrder).filter(ServiceOrder.tenant_id == tid).count()
    code = f"OS-{1001 + count}"
    so = ServiceOrder(
        tenant_id=tid,
        code=code,
        customer_name=payload.customer_name.strip(),
        customer_phone=(payload.customer_phone or "").strip(),
        equipment_subject=payload.equipment_subject.strip(),
        defect_reported=(payload.defect_reported or "").strip(),
        work_performed=(payload.work_performed or "").strip(),
        parts_used=(payload.parts_used or "").strip(),
        technician_name=(payload.technician_name or current_user.name).strip(),
        total_amount=Decimal(str(payload.total_amount or 0)),
        status=(payload.status or "aberta").strip(),
    )
    db.add(so)
    db.commit()
    db.refresh(so)
    return _serialize_service_order(so)


@router.put("/service-orders/{order_id}")
def update_service_order(
    order_id: str,
    payload: ServiceOrderIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tid = current_user.tenant_id
    so = db.query(ServiceOrder).filter(ServiceOrder.id == order_id, ServiceOrder.tenant_id == tid).first()
    if not so:
        raise HTTPException(status_code=404, detail="Ordem de Serviço não encontrada")
    prev_status = so.status
    so.customer_name = payload.customer_name.strip()
    so.customer_phone = (payload.customer_phone or "").strip()
    so.equipment_subject = payload.equipment_subject.strip()
    so.defect_reported = (payload.defect_reported or "").strip()
    so.work_performed = (payload.work_performed or "").strip()
    so.parts_used = (payload.parts_used or "").strip()
    so.technician_name = (payload.technician_name or so.technician_name or "").strip()
    so.total_amount = Decimal(str(payload.total_amount or 0))
    so.status = (payload.status or so.status).strip()
    so.updated_at = datetime.now(timezone.utc)

    if payload.launch_financial and so.status == "concluida" and prev_status != "concluida" and float(so.total_amount or 0) > 0:
        today = date.today()
        db.add(Transaction(
            tenant_id=tid,
            type="INCOME",
            category=f"Ordem de Serviço · {so.code}",
            amount=so.total_amount,
            due_date=today,
            payment_date=today,
            status="PAID",
            payment_method="PIX",
            notes=f"{so.code} · {so.customer_name} · {so.equipment_subject}",
        ))
    db.commit()
    db.refresh(so)
    return _serialize_service_order(so)


@router.post("/service-orders/{order_id}/sign")
def sign_service_order(
    order_id: str,
    payload: ServiceOrderSignIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tid = current_user.tenant_id
    so = db.query(ServiceOrder).filter(ServiceOrder.id == order_id, ServiceOrder.tenant_id == tid).first()
    if not so:
        raise HTTPException(status_code=404, detail="Ordem de Serviço não encontrada")
    sig = (payload.signature_data or "").strip()
    if not sig.startswith("data:image/"):
        raise HTTPException(status_code=400, detail="Assinatura inválida.")
    so.signature_data = sig
    so.signed_by = (payload.signed_by or so.customer_name).strip()
    so.signed_at = datetime.now(timezone.utc)
    so.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(so)
    return _serialize_service_order(so)


@router.delete("/service-orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    so = db.query(ServiceOrder).filter(
        ServiceOrder.id == order_id,
        ServiceOrder.tenant_id == current_user.tenant_id,
    ).first()
    if not so:
        raise HTTPException(status_code=404, detail="Ordem de Serviço não encontrada")
    db.delete(so)
    db.commit()
    return None


# ================= BLOQUEIO DE HORÁRIOS NA AGENDA =================
class ScheduleBlockIn(BaseModel):
    title: str
    block_date: str  # YYYY-MM-DD
    start_time: Optional[str] = "00:00"
    end_time: Optional[str] = "23:59"
    all_day: bool = False
    professional_name: Optional[str] = ""


def _serialize_schedule_block(sb: ScheduleBlock) -> dict:
    return {
        "id": sb.id,
        "title": sb.title,
        "block_date": sb.block_date,
        "start_time": "00:00" if sb.all_day else (sb.start_time or "00:00"),
        "end_time": "23:59" if sb.all_day else (sb.end_time or "23:59"),
        "all_day": bool(sb.all_day),
        "professional_name": sb.professional_name or "",
    }


@router.get("/schedule-blocks")
def list_schedule_blocks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.tenant_id == current_user.tenant_id)
        .order_by(ScheduleBlock.block_date.asc(), ScheduleBlock.start_time.asc())
        .all()
    )
    return [_serialize_schedule_block(r) for r in rows]


@router.post("/schedule-blocks", status_code=status.HTTP_201_CREATED)
def create_schedule_block(
    payload: ScheduleBlockIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        date.fromisoformat(payload.block_date.strip())
    except ValueError:
        raise HTTPException(status_code=400, detail="Data inválida. Use YYYY-MM-DD.")
    sb = ScheduleBlock(
        tenant_id=current_user.tenant_id,
        title=payload.title.strip() or "Horário bloqueado",
        block_date=payload.block_date.strip(),
        start_time="00:00" if payload.all_day else (payload.start_time or "08:00").strip()[:5],
        end_time="23:59" if payload.all_day else (payload.end_time or "18:00").strip()[:5],
        all_day=bool(payload.all_day),
        professional_name=(payload.professional_name or "").strip(),
    )
    db.add(sb)
    db.commit()
    db.refresh(sb)
    return _serialize_schedule_block(sb)


@router.delete("/schedule-blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule_block(
    block_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sb = db.query(ScheduleBlock).filter(
        ScheduleBlock.id == block_id,
        ScheduleBlock.tenant_id == current_user.tenant_id,
    ).first()
    if not sb:
        raise HTTPException(status_code=404, detail="Bloqueio não encontrado")
    db.delete(sb)
    db.commit()
    return None
