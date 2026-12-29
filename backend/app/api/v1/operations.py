import json
from datetime import datetime, date, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_user, require_roles
from app.models.user import User
from app.models.transaction import Transaction
from app.models.operations import (
    TeamMember,
    Supplier,
    QueueItem,
    MonthlyGoal,
    WhatsAppReminder,
    Quote,
    InventoryItem,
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
