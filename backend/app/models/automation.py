import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Boolean, Text, DateTime, ForeignKey
from app.core.database import Base


class AutomationRule(Base):
    """Configuração Liga/Desliga e parâmetros editáveis de cada automação por empresa."""
    __tablename__ = "automation_rules"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_key = Column(String(50), nullable=False, index=True)
    name = Column(String(140), nullable=False)
    category = Column(String(40), nullable=False, default="Operacional")  # Dono, Financeiro, Comercial, Estoque
    description = Column(Text, nullable=True)
    is_enabled = Column(Boolean, nullable=False, default=True)
    schedule_time = Column(String(10), nullable=False, default="08:00")
    param_days = Column(Integer, nullable=False, default=0)
    runs_count = Column(Integer, nullable=False, default=0)
    last_run_at = Column(DateTime, nullable=True)
    last_summary = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AutomationRun(Base):
    """Histórico auditável de cada execução automática ou manual do motor de automações."""
    __tablename__ = "automation_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_key = Column(String(50), nullable=False, index=True)
    rule_name = Column(String(140), nullable=False)
    trigger = Column(String(20), nullable=False, default="manual")  # manual, scheduled, cascade
    items_affected = Column(Integer, nullable=False, default=0)
    summary = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="ok")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
