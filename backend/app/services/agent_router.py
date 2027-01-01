"""
Motor de Roteamento de Intenções do Agente do Dono.
Funciona imediatamente sem custo externo para testar o alicerce completo e já está
arquitetado para receber um provedor LLM (Gemini / OpenAI) via Function Calling.
"""
import re
from typing import Dict, Any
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

    # 1. REGISTRO DE DESPESA OU RECEITA
    if any(k in low for k in ["despesa", "gasto", "paguei", "saída", "saida"]) and _extract_amount(text) is not None:
        amount = _extract_amount(text)
        method = _extract_payment_method(low)
        # Extrai descrição removendo palavras-chave e números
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

    # 2. CADASTRO DE CLIENTE
    m_cust = re.match(r"^(?:cadastrar|novo)\s+cliente\s+(.+)$", text, re.IGNORECASE)
    if m_cust:
        rest = m_cust.group(1).strip()
        phone_match = re.search(r"(\(?\d{2}\)?\s?\d{4,5}-?\d{4}|\d{10,13})", rest)
        phone = phone_match.group(1) if phone_match else ""
        name = rest.replace(phone, "").strip(" -,.") if phone else rest
        if len(name) >= 2:
            return tool_register_customer(db, tenant_id, name=name, phone=phone)

    # 3. CONSULTA DE CLIENTE
    m_search = re.match(r"^(?:buscar|pesquisar|procurar|cliente)\s+(?:cliente\s+)?(.+)$", text, re.IGNORECASE)
    if m_search and not any(k in low for k in ["cadastrar", "novo"]):
        return tool_search_customer(db, tenant_id, m_search.group(1).strip())

    # 4. CONSULTA FINANCEIRA
    if any(k in low for k in ["financeiro", "faturei", "faturamento", "saldo", "resumo", "receitas", "despesas", "caixa"]):
        return tool_financial_summary(db, tenant_id)

    # 5. CONSULTA DE AGENDA
    if any(k in low for k in ["agenda", "agendamento", "horário", "horario", "atendimento"]):
        offset = 1 if ("amanh" in low) else 0
        return tool_agenda_summary(db, tenant_id, offset_days=offset)

    # 6. CONSULTA DE ESTOQUE
    if any(k in low for k in ["estoque", "insumo", "produto", "falta"]):
        return tool_low_stock(db, tenant_id)

    # 7. CONSULTA DE FILA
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
