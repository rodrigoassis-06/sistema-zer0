"""
Camada de Ferramentas Internas do Agente do Dono (Agent Tools).
Todas as funções são isoladas por tenant_id e prontas para Function Calling (Gemini / OpenAI / Claude).
"""
from datetime import datetime, date, timedelta, time as dt_time
from decimal import Decimal
from typing import Dict, Any
from sqlalchemy.orm import Session, joinedload

from app.models.customer import Customer
from app.models.appointment import Appointment
from app.models.transaction import Transaction
from app.models.operations import QueueItem, InventoryItem, Quote


def _brl(value: float) -> str:
    s = f"{float(value or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


AGENT_TOOLS_CATALOG = [
    {"name": "consultar_financeiro", "kind": "consulta", "description": "Resumo de receitas, despesas e saldo líquido do mês atual"},
    {"name": "consultar_agenda", "kind": "consulta", "description": "Lista os agendamentos de hoje ou amanhã"},
    {"name": "consultar_estoque_baixo", "kind": "consulta", "description": "Lista itens de estoque no limite ou abaixo do mínimo"},
    {"name": "consultar_fila", "kind": "consulta", "description": "Mostra quem está em atendimento e aguardando na fila"},
    {"name": "buscar_cliente", "kind": "consulta", "description": "Pesquisa cliente por nome ou telefone"},
    {"name": "registrar_lancamento", "kind": "registro", "description": "Registra nova receita ou despesa no Financeiro"},
    {"name": "cadastrar_cliente", "kind": "registro", "description": "Cadastra um novo cliente na base da empresa"},
]


def tool_financial_summary(db: Session, tenant_id: str) -> Dict[str, Any]:
    rows = db.query(Transaction).filter(Transaction.tenant_id == tenant_id).all()
    inc_paid = sum(float(t.amount or 0) for t in rows if t.type == "INCOME" and t.status == "PAID")
    inc_pend = sum(float(t.amount or 0) for t in rows if t.type == "INCOME" and t.status != "PAID")
    exp_paid = sum(float(t.amount or 0) for t in rows if t.type == "EXPENSE" and t.status == "PAID")
    exp_pend = sum(float(t.amount or 0) for t in rows if t.type == "EXPENSE" and t.status != "PAID")
    net = inc_paid - exp_paid
    reply = (
        f"Resumo Financeiro:\n"
        f"- Receitas recebidas: {_brl(inc_paid)} (a receber: {_brl(inc_pend)})\n"
        f"- Despesas pagas: {_brl(exp_paid)} (a pagar: {_brl(exp_pend)})\n"
        f"- Saldo líquido realizado: {_brl(net)}"
    )
    return {
        "action": "consultar_financeiro",
        "data": {"inc_paid": inc_paid, "inc_pend": inc_pend, "exp_paid": exp_paid, "exp_pend": exp_pend, "net": net},
        "reply": reply,
    }


def tool_agenda_summary(db: Session, tenant_id: str, offset_days: int = 0) -> Dict[str, Any]:
    target = date.today() + timedelta(days=offset_days)
    label = "hoje" if offset_days == 0 else ("amanhã" if offset_days == 1 else target.strftime("%d/%m/%Y"))
    start_dt = datetime.combine(target, dt_time(0, 0))
    end_dt = datetime.combine(target, dt_time(23, 59, 59))
    rows = (
        db.query(Appointment)
        .options(joinedload(Appointment.customer), joinedload(Appointment.service))
        .filter(
            Appointment.tenant_id == tenant_id,
            Appointment.start_time >= start_dt,
            Appointment.start_time <= end_dt,
            Appointment.status != "CANCELLED",
        )
        .order_by(Appointment.start_time.asc())
        .all()
    )
    if not rows:
        return {"action": "consultar_agenda", "data": {"date": target.isoformat(), "count": 0}, "reply": f"Nenhum agendamento encontrado para {label} ({target.strftime('%d/%m/%Y')})."}
    lines = [f"Agenda de {label} ({target.strftime('%d/%m/%Y')}) — {len(rows)} agendamento(s):"]
    for a in rows:
        hhmm = a.start_time.strftime("%H:%M") if a.start_time else "--:--"
        cname = a.customer.name if a.customer else "Cliente"
        sname = a.service.name if a.service else "Serviço"
        lines.append(f"- {hhmm} · {cname} ({sname}) [{a.status}]")
    return {"action": "consultar_agenda", "data": {"date": target.isoformat(), "count": len(rows)}, "reply": "\n".join(lines)}


def tool_low_stock(db: Session, tenant_id: str) -> Dict[str, Any]:
    rows = db.query(InventoryItem).filter(InventoryItem.tenant_id == tenant_id).order_by(InventoryItem.name.asc()).all()
    low = [i for i in rows if i.quantity <= i.min_quantity]
    if not low:
        return {"action": "consultar_estoque_baixo", "data": {"low_count": 0}, "reply": f"Estoque saudável! Todos os {len(rows)} itens estão acima do mínimo."}
    lines = [f"Alerta de Estoque Baixo ({len(low)} item(ns)):"]
    for i in low:
        lines.append(f"- {i.name}: {i.quantity} {i.unit} (mínimo: {i.min_quantity} {i.unit})")
    return {"action": "consultar_estoque_baixo", "data": {"low_count": len(low)}, "reply": "\n".join(lines)}


def tool_queue_status(db: Session, tenant_id: str) -> Dict[str, Any]:
    rows = db.query(QueueItem).filter(QueueItem.tenant_id == tenant_id).order_by(QueueItem.position.asc()).all()
    active = [q for q in rows if q.status == "em_atendimento"]
    waiting = [q for q in rows if q.status == "aguardando"]
    lines = [f"Fila de Atendimento: {len(active)} em atendimento, {len(waiting)} aguardando."]
    for q in active:
        lines.append(f"- Em atendimento: {q.customer} ({q.service})")
    for q in waiting[:5]:
        lines.append(f"- Aguardando: {q.customer} ({q.service})")
    return {"action": "consultar_fila", "data": {"active": len(active), "waiting": len(waiting)}, "reply": "\n".join(lines)}


def tool_search_customer(db: Session, tenant_id: str, query: str) -> Dict[str, Any]:
    q = (query or "").strip().lower()
    rows = db.query(Customer).filter(Customer.tenant_id == tenant_id).order_by(Customer.name.asc()).all()
    matches = [c for c in rows if q in (c.name or "").lower() or q in (c.phone or "").lower()]
    if not matches:
        return {"action": "buscar_cliente", "data": {"count": 0}, "reply": f"Nenhum cliente encontrado para '{query}'."}
    lines = [f"Clientes encontrados ({len(matches)}):"]
    for c in matches[:5]:
        lines.append(f"- {c.name} · Tel: {c.phone or '—'} · E-mail: {c.email or '—'}")
    return {"action": "buscar_cliente", "data": {"count": len(matches)}, "reply": "\n".join(lines)}


def tool_register_transaction(
    db: Session,
    tenant_id: str,
    trx_type: str,
    amount: float,
    category: str = "Lançamento WhatsApp",
    payment_method: str = "PIX",
    notes: str = "",
) -> Dict[str, Any]:
    today = date.today()
    norm_type = "EXPENSE" if trx_type.upper() == "EXPENSE" else "INCOME"
    trx = Transaction(
        tenant_id=tenant_id,
        type=norm_type,
        category=(category or "Geral").strip()[:100],
        amount=Decimal(str(round(abs(amount), 2))),
        due_date=today,
        payment_date=today,
        status="PAID",
        payment_method=(payment_method or "PIX").upper()[:30],
        notes=f"Registrado via Agente WhatsApp · {notes}".strip(" ·"),
    )
    db.add(trx)
    db.commit()
    db.refresh(trx)
    label = "Despesa" if norm_type == "EXPENSE" else "Receita"
    return {
        "action": "registrar_lancamento",
        "data": {"id": trx.id, "type": norm_type, "amount": float(trx.amount), "category": trx.category},
        "reply": f"{label} registrada com sucesso no Financeiro:\n- Valor: {_brl(float(trx.amount))}\n- Categoria: {trx.category}\n- Forma: {trx.payment_method}\n- Data: {today.strftime('%d/%m/%Y')} (Pago)",
    }


def tool_register_customer(db: Session, tenant_id: str, name: str, phone: str) -> Dict[str, Any]:
    clean_name = name.strip()
    clean_phone = phone.strip()
    cust = Customer(
        tenant_id=tenant_id,
        name=clean_name,
        phone=clean_phone or None,
        notes="Cadastrado via Agente WhatsApp do Dono",
    )
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return {
        "action": "cadastrar_cliente",
        "data": {"id": cust.id, "name": cust.name, "phone": cust.phone or ""},
        "reply": f"Cliente cadastrado com sucesso:\n- Nome: {cust.name}\n- Telefone: {cust.phone or 'Não informado'}",
    }
