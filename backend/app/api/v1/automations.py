from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models.user import User
from app.models.automation import AutomationRule, AutomationRun
from app.services.automation_engine import ensure_default_rules, execute_automation_rule

router = APIRouter(prefix="/automations", tags=["Central de Automações"])


class AutomationRuleUpdateIn(BaseModel):
    is_enabled: Optional[bool] = None
    schedule_time: Optional[str] = None
    param_days: Optional[int] = None


def _serialize_rule(r: AutomationRule):
    return {
        "id": r.id,
        "rule_key": r.rule_key,
        "name": r.name,
        "category": r.category,
        "description": r.description or "",
        "is_enabled": bool(r.is_enabled),
        "schedule_time": r.schedule_time or "08:00",
        "param_days": int(r.param_days or 0),
        "runs_count": int(r.runs_count or 0),
        "last_run_at": r.last_run_at.strftime("%d/%m %H:%M") if r.last_run_at else "Nunca executada",
        "last_summary": r.last_summary or "Aguardando primeira execução.",
    }


@router.get("/rules")
def list_automation_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rules = ensure_default_rules(db, current_user.tenant_id)
    runs = (
        db.query(AutomationRun)
        .filter(AutomationRun.tenant_id == current_user.tenant_id)
        .order_by(AutomationRun.created_at.desc())
        .limit(25)
        .all()
    )
    enabled_count = sum(1 for r in rules if r.is_enabled)
    total_runs = sum(int(r.runs_count or 0) for r in rules)
    total_items = sum(int(x.items_affected or 0) for x in runs)
    return {
        "summary": {
            "enabled_count": enabled_count,
            "total_rules": len(rules),
            "total_runs": total_runs,
            "total_items_processed": total_items,
        },
        "rules": [_serialize_rule(r) for r in rules],
        "runs": [
            {
                "id": x.id,
                "rule_key": x.rule_key,
                "rule_name": x.rule_name,
                "trigger": x.trigger,
                "items_affected": x.items_affected,
                "summary": x.summary,
                "status": x.status,
                "created_at": x.created_at.strftime("%d/%m %H:%M") if x.created_at else "",
            }
            for x in runs
        ],
    }


@router.put("/rules/{rule_id}")
def update_automation_rule(
    rule_id: str,
    payload: AutomationRuleUpdateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rule = db.query(AutomationRule).filter(AutomationRule.id == rule_id, AutomationRule.tenant_id == current_user.tenant_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Automação não encontrada")
    if payload.is_enabled is not None:
        rule.is_enabled = bool(payload.is_enabled)
    if payload.schedule_time is not None and payload.schedule_time.strip():
        rule.schedule_time = payload.schedule_time.strip()[:10]
    if payload.param_days is not None:
        rule.param_days = max(0, min(365, int(payload.param_days)))
    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)


@router.post("/rules/{rule_key}/run")
def run_single_automation(
    rule_key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    return execute_automation_rule(db, current_user.tenant_id, rule_key, trigger="manual")


@router.post("/run-all")
def run_all_enabled_automations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rules = ensure_default_rules(db, current_user.tenant_id)
    results = []
    for r in rules:
        if r.is_enabled:
            results.append(execute_automation_rule(db, current_user.tenant_id, r.rule_key, trigger="manual"))
    return {"executed": len(results), "results": results}
