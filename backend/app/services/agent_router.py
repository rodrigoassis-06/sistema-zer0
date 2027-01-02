"""
Motor de Roteamento de Intenções do Agente do Dono.
- Se GEMINI_API_KEY estiver configurada no ambiente: usa Gemini 2.5 Flash com Function Calling
  nativo conectado diretamente às ferramentas reais em agent_tools.py.
- Se GEMINI_API_KEY não estiver configurada (modo demonstração gratuita): usa o roteador local
  determinístico sem custo algum.
"""
import os
import re
from typing import Dict, Any, Optional
import httpx
from sqlalchemy.orm import Session

from app.services.agent_tools import (
    tool_financial_summary,
    tool_agenda_summary,
    tool_low_stock,
    tool_queue_status,
    tool_search_customer,
    tool_register_transaction,
    tool_register_customer,
)

GEMINI_FUNCTION_DECLARATIONS = [
    {
        "name": "consultar_financeiro",
        "description": "Retorna o resumo financeiro do mês (receitas pagas, a receber, despesas pagas, a pagar e saldo líquido).",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "consultar_agenda",
        "description": "Lista os agendamentos de hoje (offset_days=0) ou amanhã (offset_days=1).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "offset_days": {"type": "INTEGER", "description": "0 para hoje, 1 para amanhã"},
            },
        },
    },
    {
        "name": "consultar_estoque_baixo",
        "description": "Lista itens de estoque no limite ou abaixo do mínimo recomendado.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "consultar_fila",
        "description": "Mostra quem está em atendimento e aguardando na fila do dia.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "buscar_cliente",
        "description": "Pesquisa um cliente pelo nome ou telefone.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"query": {"type": "STRING", "description": "Nome ou telefone do cliente"}},
            "required": ["query"],
        },
    },
    {
        "name": "registrar_lancamento",
        "description": "Registra uma nova receita (INCOME) ou despesa (EXPENSE) paga no Financeiro.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "trx_type": {"type": "STRING", "enum": ["INCOME", "EXPENSE"]},
                "amount": {"type": "NUMBER", "description": "Valor em reais"},
                "category": {"type": "STRING", "description": "Categoria curta, ex: Energia, Aluguel, Serviços"},
                "payment_method": {"type": "STRING", "description": "PIX, CREDIT_CARD, DEBIT_CARD, CASH ou BOLETO"},
            },
            "required": ["trx_type", "amount", "category"],
        },
    },
    {
        "name": "cadastrar_cliente",
        "description": "Cadastra um novo cliente na base da empresa.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "name": {"type": "STRING", "description": "Nome completo do cliente"},
                "phone": {"type": "STRING", "description": "Telefone/WhatsApp com DDD"},
            },
            "required": ["name"],
        },
    },
]


def _execute_tool_call(db: Session, tenant_id: str, fn_name: str, args: Dict[str, Any], raw_text: str) -> Optional[Dict[str, Any]]:
    if fn_name == "consultar_financeiro":
        return tool_financial_summary(db, tenant_id)
    if fn_name == "consultar_agenda":
        return tool_agenda_summary(db, tenant_id, offset_days=int(args.get("offset_days", 0) or 0))
    if fn_name == "consultar_estoque_baixo":
        return tool_low_stock(db, tenant_id)
    if fn_name == "consultar_fila":
        return tool_queue_status(db, tenant_id)
    if fn_name == "buscar_cliente":
        return tool_search_customer(db, tenant_id, str(args.get("query", "")))
    if fn_name == "registrar_lancamento":
        return tool_register_transaction(
            db,
            tenant_id,
            trx_type=str(args.get("trx_type", "EXPENSE")),
            amount=float(args.get("amount", 0)),
            category=str(args.get("category", "Geral")),
            payment_method=str(args.get("payment_method", "PIX")),
            notes=raw_text,
        )
    if fn_name == "cadastrar_cliente":
        return tool_register_customer(
            db,
            tenant_id,
            name=str(args.get("name", "")),
            phone=str(args.get("phone", "")),
        )
    return None


def _try_gemini_flash_route(db: Session, tenant_id: str, text: str) -> Optional[Dict[str, Any]]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    niche_ctx = os.getenv("AGENT_NICHE_CONTEXT", "").strip()
    sys_prompt = (
        f"{niche_ctx} " if niche_ctx else
        "Você é o assistente executivo exclusivo do dono da empresa no Sistema Zero via WhatsApp. "
    ) + (
        "Sempre use a ferramenta apropriada para consultar ou registrar dados reais no banco. "
        "Responda em português do Brasil de forma objetiva, profissional e sem emojis excessivos."
    )
    body = {
        "systemInstruction": {
            "parts": [{"text": sys_prompt}]
        },
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "tools": [{"functionDeclarations": GEMINI_FUNCTION_DECLARATIONS}],
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, json=body)
            if resp.status_code != 200:
                return None
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return None
            parts = candidates[0].get("content", {}).get("parts", [])
            for part in parts:
                if "functionCall" in part:
                    fc = part["functionCall"]
                    res = _execute_tool_call(db, tenant_id, fc.get("name", ""), fc.get("args") or {}, text)
                    if res:
                        return res
            for part in parts:
                if "text" in part and part["text"].strip():
                    return {"action": "gemini_reply", "data": {"model": model}, "reply": part["text"].strip()}
    except Exception:
        return None
    return None


def _extract_amount(text: str):
    m = re.search(r"(?:r\$\s*)?(\d+(?:[.,]\d{1,2})?)", text, re.IGNORECASE)
    if not m:
        return None
    raw = m.group(1).replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _extract_payment_method(text_lower: str) -> str:
    if "pix" in text_lower:
        return "PIX"
    if "cart" in text_lower or "cred" in text_lower or "créd" in text_lower:
        return "CREDIT_CARD"
    if "deb" in text_lower or "déb" in text_lower:
        return "DEBIT_CARD"
    if "dinheiro" in text_lower:
        return "CASH"
    if "boleto" in text_lower:
        return "BOLETO"
    return "PIX"


def route_owner_message(db: Session, tenant_id: str, raw_text: str) -> Dict[str, Any]:
    text = (raw_text or "").strip()
    low = text.lower()

    if not text or any(k in low for k in ["ajuda", "comandos", "menu", "o que voce faz", "o que você faz"]):
        return {
            "action": "ajuda",
            "data": {},
            "reply": (
                "Comandos disponíveis no Agente do Dono:\n"
                "- Consultas: 'financeiro', 'agenda hoje', 'agenda amanhã', 'estoque baixo', 'fila', 'buscar cliente [nome]'\n"
                "- Registros: 'despesa 180 energia pix', 'receita 250 consultoria pix', 'cadastrar cliente João Silva 11999998888'"
            ),
        }

    # Se GEMINI_API_KEY estiver ativa na VPS do cliente, roteia via Gemini Flash (Function Calling)
    gemini_result = _try_gemini_flash_route(db, tenant_id, text)
    if gemini_result:
        return gemini_result

    # Fallback local gratuito (sem depender de API externa)
    if any(k in low for k in ["despesa", "gasto", "paguei", "saída", "saida"]) and _extract_amount(text) is not None:
        amount = _extract_amount(text)
        method = _extract_payment_method(low)
        desc = re.sub(r"\b(lan[çc]ar|registra[r]?|despesa|gasto|paguei|sa[ií]da|de|no|na|em|via|r\$|pix|cart[aã]o|cr[eé]dito|d[eé]bito|dinheiro|boleto)\b", "", low)
        desc = re.sub(r"\d+(?:[.,]\d{1,2})?", "", desc).strip(" -:,.")
        category = desc.title() if desc else "Despesa Geral"
        return tool_register_transaction(db, tenant_id, "EXPENSE", amount, category=category, payment_method=method, notes=text)

    if any(k in low for k in ["receita", "entrada", "recebi", "faturei "]) and _extract_amount(text) is not None:
        amount = _extract_amount(text)
        method = _extract_payment_method(low)
        desc = re.sub(r"\b(lan[çc]ar|registra[r]?|receita|entrada|recebi|faturei|de|no|na|em|via|r\$|pix|cart[aã]o|cr[eé]dito|d[eé]bito|dinheiro|boleto)\b", "", low)
        desc = re.sub(r"\d+(?:[.,]\d{1,2})?", "", desc).strip(" -:,.")
        category = desc.title() if desc else "Serviços"
        return tool_register_transaction(db, tenant_id, "INCOME", amount, category=category, payment_method=method, notes=text)

    m_cust = re.match(r"^(?:cadastrar|novo)\s+cliente\s+(.+)$", text, re.IGNORECASE)
    if m_cust:
        rest = m_cust.group(1).strip()
        phone_match = re.search(r"(\(?\d{2}\)?\s?\d{4,5}-?\d{4}|\d{10,13})", rest)
        phone = phone_match.group(1) if phone_match else ""
        name = rest.replace(phone, "").strip(" -,.") if phone else rest
        if len(name) >= 2:
            return tool_register_customer(db, tenant_id, name=name, phone=phone)

    m_search = re.match(r"^(?:buscar|pesquisar|procurar|cliente)\s+(?:cliente\s+)?(.+)$", text, re.IGNORECASE)
    if m_search and not any(k in low for k in ["cadastrar", "novo"]):
        return tool_search_customer(db, tenant_id, m_search.group(1).strip())

    if any(k in low for k in ["financeiro", "faturei", "faturamento", "saldo", "resumo", "receitas", "despesas", "caixa"]):
        return tool_financial_summary(db, tenant_id)

    if any(k in low for k in ["agenda", "agendamento", "horário", "horario", "atendimento"]):
        offset = 1 if ("amanh" in low) else 0
        return tool_agenda_summary(db, tenant_id, offset_days=offset)

    if any(k in low for k in ["estoque", "insumo", "produto", "falta"]):
        return tool_low_stock(db, tenant_id)

    if "fila" in low or "espera" in low:
        return tool_queue_status(db, tenant_id)

    return {
        "action": "fallback",
        "data": {},
        "reply": (
            "Não identifiquei o comando exato ainda. Experimente digitar:\n"
            "- 'financeiro' | 'agenda hoje' | 'estoque baixo' | 'fila'\n"
            "- 'despesa 180 energia pix' | 'receita 250 consultoria pix'\n"
            "- 'cadastrar cliente Maria Souza 11988887777' | 'ajuda'"
        ),
    }
