import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, Text, DateTime, ForeignKey
from app.core.database import Base


class AgentAuthorizedPhone(Base):
    """Lista branca de números WhatsApp exclusivos do Dono (ADMIN) por empresa."""
    __tablename__ = "agent_authorized_phones"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    label = Column(String(120), nullable=False, default="WhatsApp do Dono")
    phone_normalized = Column(String(30), nullable=False, index=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AgentMessageLog(Base):
    """Histórico e auditoria completa de todas as mensagens/ações executadas pelo Agente."""
    __tablename__ = "agent_messages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True, index=True)
    phone_normalized = Column(String(30), nullable=False, index=True)
    provider = Column(String(30), nullable=False, default="simulator")  # simulator, evolution, meta, zapi, n8n
    incoming_text = Column(Text, nullable=False)
    intent_action = Column(String(60), nullable=False, default="unknown")
    tool_result_json = Column(Text, nullable=True)
    reply_text = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="ok")  # ok, blocked, error
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
