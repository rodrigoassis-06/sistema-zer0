"""
Modularidade por Nicho (Feature Flags) do Sistema Zero.
Permite ligar/desligar módulos inteiros por cliente via NICHE_PRESET ou ENABLED_MODULES no .env,
mantendo 1 único código-base para todos os nichos (Clínicas, Comércio, Construtoras, Serviços).
"""
import os
from typing import List

ALL_MODULES: List[str] = [
    "dashboard",
    "financial",
    "cash",
    "recurring",
    "quotes",
    "service_orders",
    "packages",
    "inventory",
    "purchases",
    "appointments",
    "queue",
    "customers",
    "team",
    "suppliers",
    "services",
    "whatsapp",
    "retention",
    "reports",
    "fiscal",
    "agent",
    "automations",
    "audit",
    "goals",
    "saldo",
]

NICHE_PRESETS = {
    "completo": ALL_MODULES,
    "clinica": [
        "dashboard", "financial", "saldo", "goals", "appointments", "queue",
        "customers", "packages", "team", "services", "whatsapp", "retention",
        "reports", "fiscal", "agent", "automations", "audit",
    ],
    "comercio": [
        "dashboard", "financial", "saldo", "goals", "cash", "recurring",
        "quotes", "inventory", "purchases", "suppliers", "customers",
        "team", "reports", "fiscal", "agent", "automations", "audit",
    ],
    "construtora": [
        "dashboard", "financial", "saldo", "goals", "recurring", "quotes", "service_orders",
        "inventory", "purchases", "suppliers", "services", "customers",
        "team", "reports", "fiscal", "agent", "automations", "audit",
    ],
    "servicos": [
        "dashboard", "financial", "saldo", "goals", "cash", "recurring",
        "quotes", "service_orders", "appointments", "queue", "customers", "team", "services",
        "whatsapp", "retention", "reports", "fiscal", "agent", "automations", "audit",
    ],
}


def get_enabled_modules() -> List[str]:
    raw_custom = os.getenv("ENABLED_MODULES", "").strip()
    if raw_custom:
        mods = [m.strip().lower() for m in raw_custom.split(",") if m.strip()]
        valid = [m for m in mods if m in ALL_MODULES]
        return valid if valid else list(ALL_MODULES)

    preset = os.getenv("NICHE_PRESET", "completo").strip().lower()
    if preset in NICHE_PRESETS:
        return list(NICHE_PRESETS[preset])
    return list(ALL_MODULES)
