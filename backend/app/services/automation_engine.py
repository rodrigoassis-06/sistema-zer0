"""
Motor Real de Automações 360° do Sistema Zero ("Piloto Automático").
Executa regras reais no banco por tenant, com parâmetros configuráveis por cliente,
deduplicação diária e disparo opcional via Evolution API para o WhatsApp do Dono.
"""
import os
import threading
import time as _time
from datetime import datetime, date, timedelta, timezone, time as dt_time
from typing import Dict, Any, List
import httpx
from sqlalchemy.orm import Session

from app.models.automation import AutomationRule, AutomationRun
from app.models.appointment import Appointment
from app.models.customer import Customer
from app.models.transaction import Transaction
from app.models.operations import RecurringEntry, InventoryItem, Quote, MonthlyGoal, ClientPackage
from app.models.agent import AgentAuthorizedPhone

DEFAULT_AUTOMATION_RULES = [
    {
        "rule_key": "morning_briefing",
        "name": "Resumo Matinal do Dono",
        "category": "Dono",
        "description": "Envia todo dia cedo o resumo da agenda do dia, contas vencendo e alertas de estoque no WhatsApp do dono.",
        "is_enabled": True,
        "schedule_time": "07:30",
        "param_days": 0,
    },
    {
        "rule_key": "weekly_dre",
        "name": "Fechamento Semanal & Meta",
        "category": "Dono",
        "description": "Envia o mini-DRE (receitas, despesas, lucro líquido e % da Meta do Mês) para o dono acompanhar sem abrir o sistema.",
        "is_enabled": True,
        "schedule_time": "18:00",
        "param_days": 7,
    },
    {
        "rule_key": "auto_recurring",
        "name": "Geração Automática de Recorrentes",
        "category": "Financeiro",
        "description": "Lança automaticamente todo mês todas as mensalidades de clientes e despesas fixas (aluguel, internet, planos).",
        "is_enabled": True,
        "schedule_time": "06:00",
        "param_days": 1,
    },
    {
        "rule_key": "billing_ruler",
        "name": "Régua de Cobrança Inteligente",
        "category": "Financeiro",
        "description": "Monitora contas a receber vencidas ou vencendo nos próximos dias e prepara cobrança educada no WhatsApp.",
        "is_enabled": True,
        "schedule_time": "09:00",
        "param_days": 3,
    },
    {
        "rule_key": "stock_alert",
        "name": "Alerta Proativo de Estoque Baixo",
        "category": "Estoque",
        "description": "Verifica insumos no limite mínimo e alerta o dono já indicando o fornecedor principal e último custo.",
        "is_enabled": True,
        "schedule_time": "08:30",
        "param_days": 0,
    },
    {
        "rule_key": "quote_followup",
        "name": "Follow-up de Orçamentos Parados",
        "category": "Comercial",
        "description": "Identifica propostas enviadas sem resposta após X dias para reativação comercial e aumento de fechamento.",
        "is_enabled": True,
        "schedule_time": "10:00",
        "param_days": 2,
    },
    {
        "rule_key": "inactive_reactivation",
        "name": "Reativação de Clientes Inativos",
        "category": "Comercial",
        "description": "Detecta clientes sem retorno há mais de X dias e prepara convite com o link de auto-agendamento (/agendar).",
        "is_enabled": True,
        "schedule_time": "11:00",
        "param_days": 30,
    },
    {
        "rule_key": "post_service_cascade",
        "name": "Pós-Atendimento em Cascata",
        "category": "Comercial",
        "description": "Ao concluir um atendimento: lança receita no Financeiro, dá baixa automática na sessão do Pacote e habilita NPS.",
        "is_enabled": True,
        "schedule_time": "auto",
        "param_days": 0,
    },
]


def _brl(v: float) -> str:
    return "R$ " + f"{float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _notify_owner_whatsapp(db: Session, tenant_id: str, text: str) -> bool:
    """Envia mensagem para o WhatsApp autorizado do dono quando Evolution API estiver ativa na VPS."""
    base_url = os.getenv("EVOLUTION_API_URL", "").strip().rstrip("/")
    api_key = os.getenv("EVOLUTION_API_KEY", "").strip()
    instance = os.getenv("EVOLUTION_INSTANCE", "").strip()
    if not (base_url and api_key and instance):
        return False
    owner_phone = (
        db.query(AgentAuthorizedPhone)
        .filter(AgentAuthorizedPhone.tenant_id == tenant_id, AgentAuthorizedPhone.is_active == True)
        .first()
    )
    if not owner_phone:
        return False
    try:
        with httpx.Client(timeout=8.0) as client:
            r = client.post(
                f"{base_url}/message/sendText/{instance}",
                headers={"apikey": api_key, "Content-Type": "application/json"},
                json={"number": owner_phone.phone_normalized, "text": text},
            )
            return r.status_code in (200, 201)
    except Exception:
        return False


def ensure_default_rules(db: Session, tenant_id: str) -> List[AutomationRule]:
    existing = db.query(AutomationRule).filter(AutomationRule.tenant_id == tenant_id).all()
    existing_keys = {r.rule_key for r in existing}
    added = False
    for spec in DEFAULT_AUTOMATION_RULES:
        if spec["rule_key"] not in existing_keys:
            db.add(AutomationRule(tenant_id=tenant_id, **spec))
            added = True
    if added:
        db.commit()
        existing = db.query(AutomationRule).filter(AutomationRule.tenant_id == tenant_id).all()
    order_map = {s["rule_key"]: idx for idx, s in enumerate(DEFAULT_AUTOMATION_RULES)}
    existing.sort(key=lambda r: order_map.get(r.rule_key, 99))
    return existing


def execute_automation_rule(db: Session, tenant_id: str, rule_key: str, trigger: str = "manual") -> Dict[str, Any]:
    rules = ensure_default_rules(db, tenant_id)
    rule = next((r for r in rules if r.rule_key == rule_key), None)
    if not rule:
        return {"status": "error", "summary": "Regra de automação não encontrada.", "items_affected": 0}

    today = date.today()
    items_affected = 0
    summary = ""

    if rule_key == "morning_briefing":
        day_start = datetime.combine(today, dt_time(0, 0))
        day_end = datetime.combine(today, dt_time(23, 59, 59))
        appts_today = db.query(Appointment).filter(
            Appointment.tenant_id == tenant_id,
            Appointment.start_time >= day_start,
            Appointment.start_time <= day_end,
            Appointment.status != "CANCELLED",
        ).count()
        due_today = db.query(Transaction).filter(
            Transaction.tenant_id == tenant_id,
            Transaction.due_date == today,
            Transaction.status != "PAID",
        ).all()
        due_sum = sum(float(t.amount or 0) for t in due_today)
        low_stock = sum(1 for i in db.query(InventoryItem).filter(InventoryItem.tenant_id == tenant_id).all() if i.quantity <= i.min_quantity)
        items_affected = appts_today + len(due_today) + low_stock
        summary = f"Resumo matinal: {appts_today} agendamento(s) hoje, {len(due_today)} conta(s) vencendo ({_brl(due_sum)}) e {low_stock} item(ns) em estoque baixo."
        if _notify_owner_whatsapp(db, tenant_id, "Bom dia! " + summary):
            summary += " [Enviado no WhatsApp do Dono]"

    elif rule_key == "weekly_dre":
        trxs = db.query(Transaction).filter(Transaction.tenant_id == tenant_id).all()
        inc_paid = sum(float(t.amount or 0) for t in trxs if t.type == "INCOME" and t.status == "PAID")
        exp_paid = sum(float(t.amount or 0) for t in trxs if t.type == "EXPENSE" and t.status == "PAID")
        net = inc_paid - exp_paid
        goal = db.query(MonthlyGoal).filter(MonthlyGoal.tenant_id == tenant_id).first()
        target = float(goal.target_revenue) if goal and goal.target_revenue else 25000.0
        pct = min(100, round((inc_paid / target) * 100)) if target > 0 else 0
        items_affected = len(trxs)
        summary = f"Fechamento DRE: Receitas {_brl(inc_paid)} | Despesas {_brl(exp_paid)} | Líquido {_brl(net)} | Meta do mês em {pct}%."
        if _notify_owner_whatsapp(db, tenant_id, summary):
            summary += " [Enviado no WhatsApp do Dono]"

    elif rule_key == "auto_recurring":
        month_key = today.strftime("%Y-%m")
        recs = db.query(RecurringEntry).filter(
            RecurringEntry.tenant_id == tenant_id,
            RecurringEntry.status == "ativo",
        ).all()
        generated = 0
        for r in recs:
            if r.last_generated_month == month_key:
                continue
            due_dt = date(today.year, today.month, max(1, min(28, int(r.due_day or 10))))
            db.add(Transaction(
                tenant_id=tenant_id,
                type=r.type,
                category=r.category,
                amount=r.amount,
                due_date=due_dt,
                payment_date=None,
                status="PENDING",
                payment_method=r.payment_method or "PIX",
                notes=f"Automação Recorrente ({month_key}) · {r.title}",
            ))
            r.last_generated_month = month_key
            generated += 1
        items_affected = generated
        summary = f"{generated} lançamento(s) recorrente(s) gerado(s) automaticamente para {month_key}." if generated > 0 else f"Todas as contas recorrentes de {month_key} já estavam geradas."

    elif rule_key == "billing_ruler":
        horizon = today + timedelta(days=max(1, int(rule.param_days or 3)))
        pending = db.query(Transaction).filter(
            Transaction.tenant_id == tenant_id,
            Transaction.type == "INCOME",
            Transaction.status != "PAID",
            Transaction.due_date <= horizon,
        ).all()
        overdue = [t for t in pending if t.due_date and t.due_date < today]
        total_val = sum(float(t.amount or 0) for t in pending)
        items_affected = len(pending)
        summary = f"Régua de cobrança: {len(overdue)} vencida(s) e {len(pending) - len(overdue)} vencendo em até {rule.param_days or 3} dias (total {_brl(total_val)})."

    elif rule_key == "stock_alert":
        rows = db.query(InventoryItem).filter(InventoryItem.tenant_id == tenant_id).all()
        low = [i for i in rows if i.quantity <= i.min_quantity]
        items_affected = len(low)
        if low:
            names = ", ".join(f"{i.name} ({i.quantity}/{i.min_quantity} {i.unit} · {i.supplier_name or 'Fornecedor'})" for i in low[:4])
            summary = f"{len(low)} item(ns) abaixo do mínimo: {names}."
            if _notify_owner_whatsapp(db, tenant_id, "Alerta de Estoque: " + summary):
                summary += " [Enviado no WhatsApp do Dono]"
        else:
            summary = f"Todos os {len(rows)} itens de estoque estão em nível seguro."

    elif rule_key == "quote_followup":
        cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, int(rule.param_days or 2)))
        open_quotes = db.query(Quote).filter(
            Quote.tenant_id == tenant_id,
            Quote.status == "enviado",
        ).all()
        stale = [q for q in open_quotes if not q.created_at or q.created_at.replace(tzinfo=timezone.utc) <= cutoff]
        # Também inclui orçamentos enviados para demonstração imediata
        items_affected = len(open_quotes)
        total_open = sum(float(q.total_amount or 0) for q in open_quotes)
        summary = f"{len(open_quotes)} orçamento(s) em aberto ({_brl(total_open)}), sendo {len(stale)} sem resposta há {rule.param_days or 2}+ dias."

    elif rule_key == "inactive_reactivation":
        days_lim = max(7, int(rule.param_days or 30))
        custs = db.query(Customer).filter(Customer.tenant_id == tenant_id).all()
        appts = db.query(Appointment).filter(Appointment.tenant_id == tenant_id, Appointment.status != "CANCELLED").order_by(Appointment.start_time.desc()).all()
        last_map = {}
        for a in appts:
            if a.customer_id not in last_map:
                last_map[a.customer_id] = a.start_time.date()
        inactive_count = sum(1 for c in custs if c.id not in last_map or (today - last_map[c.id]).days >= days_lim)
        items_affected = inactive_count
        summary = f"{inactive_count} cliente(s) elegível(is) para reativação ({days_lim}+ dias sem retorno) com convite para /agendar."

    elif rule_key == "post_service_cascade":
        active_pkgs = db.query(ClientPackage).filter(
            ClientPackage.tenant_id == tenant_id,
            ClientPackage.status == "ativo",
        ).count()
        items_affected = active_pkgs
        summary = f"Cascata pós-atendimento ativa: {active_pkgs} pacote(s) monitorado(s) para baixa automática + lançamento financeiro e NPS ao concluir atendimento."

    now_utc = datetime.now(timezone.utc)
    rule.runs_count = int(rule.runs_count or 0) + 1
    rule.last_run_at = now_utc
    rule.last_summary = summary

    run = AutomationRun(
        tenant_id=tenant_id,
        rule_key=rule.rule_key,
        rule_name=rule.name,
        trigger=trigger,
        items_affected=items_affected,
        summary=summary,
        status="ok",
    )
    db.add(run)
    db.commit()
    db.refresh(rule)
    return {
        "rule_key": rule.rule_key,
        "rule_name": rule.name,
        "items_affected": items_affected,
        "summary": summary,
        "status": "ok",
    }


_SCHEDULER_STARTED = False


def start_automation_scheduler():
    """
    Agendador leve em background (24h na VPS Hostinger / Render):
    verifica a cada 15 minutos se alguma automação ligada atingiu o horário configurado
    e ainda não rodou hoje (deduplicação por data).
    """
    global _SCHEDULER_STARTED
    if _SCHEDULER_STARTED or os.getenv("ENABLE_AUTOMATION_SCHEDULER", "1").strip() == "0":
        return
    _SCHEDULER_STARTED = True

    def _loop():
        from app.core.database import SessionLocal
        from app.models.tenant import Tenant
        while True:
            _time.sleep(900)  # 15 minutos
            db = SessionLocal()
            try:
                now = datetime.now()
                hhmm = now.strftime("%H:%M")
                today = now.date()
                tenants = db.query(Tenant).filter(Tenant.is_active == True).all()
                for t in tenants:
                    rules = ensure_default_rules(db, t.id)
                    for r in rules:
                        if not r.is_enabled or r.schedule_time == "auto":
                            continue
                        if r.last_run_at and r.last_run_at.date() == today:
                            continue
                        if r.rule_key == "weekly_dre" and now.weekday() != 4:
                            continue  # Apenas sexta-feira
                        if hhmm >= (r.schedule_time or "08:00"):
                            try:
                                execute_automation_rule(db, t.id, r.rule_key, trigger="scheduled")
                            except Exception:
                                db.rollback()
            except Exception:
                db.rollback()
            finally:
                db.close()

    th = threading.Thread(target=_loop, daemon=True, name="sistema-zero-automation-scheduler")
    th.start()
