import json
import os
import re
from typing import Any, Dict, Optional
import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models.user import User
from app.models.agent import AgentAuthorizedPhone, AgentMessageLog
from app.services.agent_tools import AGENT_TOOLS_CATALOG
from app.services.agent_router import route_owner_message

router = APIRouter(prefix="/agent", tags=["Agente WhatsApp do Dono"])


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    # Normaliza telefones brasileiros (adiciona 55 se vier com 10 ou 11 dígitos)
    if len(digits) in (10, 11) and not digits.startswith("55"):
        digits = "55" + digits
    return digits


class AuthorizedPhoneIn(BaseModel):
    label: str = "WhatsApp do Dono"
    phone: str


class SimulateMessageIn(BaseModel):
    text: str


class WebhookMessageIn(BaseModel):
    phone: str
    text: str
    provider: Optional[str] = "whatsapp"


# ================= GESTÃO DE NÚMEROS DO DONO (SOMENTE ADMIN) =================
@router.get("/phones")
def list_authorized_phones(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rows = (
        db.query(AgentAuthorizedPhone)
        .filter(AgentAuthorizedPhone.tenant_id == current_user.tenant_id)
        .order_by(AgentAuthorizedPhone.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "label": r.label,
            "phone": r.phone_normalized,
            "is_active": r.is_active,
        }
        for r in rows
    ]


@router.post("/phones", status_code=status.HTTP_201_CREATED)
def add_authorized_phone(
    payload: AuthorizedPhoneIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    norm = normalize_phone(payload.phone)
    if len(norm) < 10:
        raise HTTPException(status_code=400, detail="Informe um número de WhatsApp válido com DDD.")
    existing = (
        db.query(AgentAuthorizedPhone)
        .filter(AgentAuthorizedPhone.tenant_id == current_user.tenant_id, AgentAuthorizedPhone.phone_normalized == norm)
        .first()
    )
    if existing:
        existing.is_active = True
        existing.label = payload.label.strip() or existing.label
        db.commit()
        db.refresh(existing)
        return {"id": existing.id, "label": existing.label, "phone": existing.phone_normalized, "is_active": existing.is_active}

    item = AgentAuthorizedPhone(
        tenant_id=current_user.tenant_id,
        label=payload.label.strip() or "WhatsApp do Dono",
        phone_normalized=norm,
        is_active=True,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "label": item.label, "phone": item.phone_normalized, "is_active": item.is_active}


@router.delete("/phones/{phone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_authorized_phone(
    phone_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    item = (
        db.query(AgentAuthorizedPhone)
        .filter(AgentAuthorizedPhone.id == phone_id, AgentAuthorizedPhone.tenant_id == current_user.tenant_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Número não encontrado")
    db.delete(item)
    db.commit()
    return None


@router.get("/tools")
def list_agent_tools(
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    return AGENT_TOOLS_CATALOG


@router.get("/logs")
def list_agent_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    rows = (
        db.query(AgentMessageLog)
        .filter(AgentMessageLog.tenant_id == current_user.tenant_id)
        .order_by(AgentMessageLog.created_at.desc())
        .limit(40)
        .all()
    )
    return [
        {
            "id": r.id,
            "phone": r.phone_normalized,
            "provider": r.provider,
            "incoming_text": r.incoming_text,
            "intent_action": r.intent_action,
            "reply_text": r.reply_text,
            "status": r.status,
            "created_at": r.created_at.strftime("%d/%m %H:%M") if r.created_at else "",
        }
        for r in rows
    ]


# ================= SIMULADOR INTERNO (TESTAR AGENTE SEM WHATSAPP) =================
@router.post("/simulate")
def simulate_owner_agent(
    payload: SimulateMessageIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    result = route_owner_message(db, current_user.tenant_id, payload.text)
    log = AgentMessageLog(
        tenant_id=current_user.tenant_id,
        phone_normalized="SIMULADOR",
        provider="simulator",
        incoming_text=payload.text.strip(),
        intent_action=result.get("action", "unknown"),
        tool_result_json=json.dumps(result.get("data", {}), ensure_ascii=False),
        reply_text=result.get("reply", ""),
        status="ok",
    )
    db.add(log)
    db.commit()
    return {
        "action": result.get("action"),
        "reply": result.get("reply"),
        "data": result.get("data", {}),
    }


# ================= WEBHOOK EXTERNO (EVOLUTION / META / Z-API / N8N) =================
@router.post("/webhook")
def agent_whatsapp_webhook(
    payload: WebhookMessageIn,
    x_agent_secret: Optional[str] = Header(default=None, alias="X-Agent-Secret"),
    db: Session = Depends(get_db),
):
    expected_secret = os.getenv("AGENT_WEBHOOK_SECRET", "").strip()
    if expected_secret and x_agent_secret != expected_secret:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Chave de webhook inválida.")

    norm_phone = normalize_phone(payload.phone)
    auth_phone = (
        db.query(AgentAuthorizedPhone)
        .filter(AgentAuthorizedPhone.phone_normalized == norm_phone, AgentAuthorizedPhone.is_active == True)
        .first()
    )
    if not auth_phone:
        # Registra tentativa bloqueada sem expor nenhum dado do sistema
        log = AgentMessageLog(
            tenant_id=None,
            phone_normalized=norm_phone or "desconhecido",
            provider=payload.provider or "whatsapp",
            incoming_text=(payload.text or "")[:300],
            intent_action="blocked_unauthorized",
            reply_text="Número não autorizado.",
            status="blocked",
        )
        db.add(log)
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Número não autorizado para o Agente do Dono.")

    result = route_owner_message(db, auth_phone.tenant_id, payload.text)
    log = AgentMessageLog(
        tenant_id=auth_phone.tenant_id,
        phone_normalized=norm_phone,
        provider=payload.provider or "whatsapp",
        incoming_text=(payload.text or "").strip(),
        intent_action=result.get("action", "unknown"),
        tool_result_json=json.dumps(result.get("data", {}), ensure_ascii=False),
        reply_text=result.get("reply", ""),
        status="ok",
    )
    db.add(log)
    db.commit()

    return {
        "authorized": True,
        "action": result.get("action"),
        "reply": result.get("reply"),
    }


def _send_evolution_reply(phone: str, text: str) -> bool:
    """Envia a resposta de volta no WhatsApp do dono via Evolution API (quando configurada na VPS)."""
    base_url = os.getenv("EVOLUTION_API_URL", "").strip().rstrip("/")
    api_key = os.getenv("EVOLUTION_API_KEY", "").strip()
    instance = os.getenv("EVOLUTION_INSTANCE", "").strip()
    if not (base_url and api_key and instance):
        return False
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                f"{base_url}/message/sendText/{instance}",
                headers={"apikey": api_key, "Content-Type": "application/json"},
                json={"number": phone, "text": text},
            )
            return resp.status_code in (200, 201)
    except Exception:
        return False


@router.post("/webhook/evolution")
def agent_evolution_webhook(
    payload: Dict[str, Any],
    x_agent_secret: Optional[str] = Header(default=None, alias="X-Agent-Secret"),
    db: Session = Depends(get_db),
):
    """
    Webhook nativo para Evolution API v2 (evento messages.upsert).
    Ignora mensagens enviadas pelo próprio bot, valida lista branca do Dono e responde no WhatsApp.
    """
    expected_secret = os.getenv("AGENT_WEBHOOK_SECRET", "").strip()
    if expected_secret and x_agent_secret != expected_secret:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Chave de webhook inválida.")

    event = str(payload.get("event", "")).lower()
    if event and event != "messages.upsert":
        return {"ignored": True, "reason": f"event={event}"}

    data = payload.get("data") or {}
    key = data.get("key") or {}
    if key.get("fromMe"):
        return {"ignored": True, "reason": "fromMe"}

    remote_jid = str(key.get("remoteJid") or "")
    if not remote_jid or "@g.us" in remote_jid:
        return {"ignored": True, "reason": "group_or_empty"}

    raw_phone = remote_jid.split("@")[0]
    norm_phone = normalize_phone(raw_phone)
    msg = data.get("message") or {}
    text = (
        msg.get("conversation")
        or (msg.get("extendedTextMessage") or {}).get("text")
        or ""
    ).strip()
    if not text:
        return {"ignored": True, "reason": "non_text_message"}

    auth_phone = (
        db.query(AgentAuthorizedPhone)
        .filter(AgentAuthorizedPhone.phone_normalized == norm_phone, AgentAuthorizedPhone.is_active == True)
        .first()
    )
    if not auth_phone:
        db.add(AgentMessageLog(
            tenant_id=None,
            phone_normalized=norm_phone or "desconhecido",
            provider="evolution",
            incoming_text=text[:300],
            intent_action="blocked_unauthorized",
            reply_text="Número não autorizado.",
            status="blocked",
        ))
        db.commit()
        return {"authorized": False, "ignored": True}

    result = route_owner_message(db, auth_phone.tenant_id, text)
    reply_text = result.get("reply", "")
    sent = _send_evolution_reply(norm_phone, reply_text)

    db.add(AgentMessageLog(
        tenant_id=auth_phone.tenant_id,
        phone_normalized=norm_phone,
        provider="evolution",
        incoming_text=text,
        intent_action=result.get("action", "unknown"),
        tool_result_json=json.dumps(result.get("data", {}), ensure_ascii=False),
        reply_text=reply_text,
        status="ok",
    ))
    db.commit()
    return {"authorized": True, "action": result.get("action"), "reply": reply_text, "whatsapp_sent": sent}
