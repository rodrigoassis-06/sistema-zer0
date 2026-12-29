import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Numeric, DateTime, ForeignKey
from app.core.database import Base


class TeamMember(Base):
    __tablename__ = "team_members"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    role = Column(String(120), nullable=False, default="Especialista")
    phone = Column(String(40), nullable=True)
    email = Column(String(150), nullable=True)
    commission = Column(Integer, nullable=False, default=40)
    services_count = Column(Integer, nullable=False, default=0)
    commission_total = Column(Numeric(12, 2), nullable=False, default=0)
    status = Column(String(30), nullable=False, default="ativo")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    category = Column(String(120), nullable=False, default="Geral")
    contact = Column(String(120), nullable=True)
    phone = Column(String(40), nullable=True)
    payment_terms = Column(String(80), nullable=True, default="A Combinar")
    status = Column(String(30), nullable=False, default="ativo")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class QueueItem(Base):
    __tablename__ = "queue_items"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    position = Column(Integer, nullable=False, default=1)
    customer = Column(String(150), nullable=False)
    service = Column(String(150), nullable=False)
    staff = Column(String(120), nullable=True, default="A definir")
    time = Column(String(20), nullable=True)
    arrival = Column(String(20), nullable=True)
    status = Column(String(30), nullable=False, default="aguardando")  # aguardando, em_atendimento, concluido
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class MonthlyGoal(Base):
    __tablename__ = "monthly_goals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    target_revenue = Column(Numeric(12, 2), nullable=False, default=25000)
    target_appts = Column(Integer, nullable=False, default=150)
    work_days = Column(Integer, nullable=False, default=22)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class WhatsAppReminder(Base):
    __tablename__ = "whatsapp_reminders"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    customer = Column(String(150), nullable=False)
    phone = Column(String(40), nullable=False)
    service = Column(String(150), nullable=False)
    date_label = Column(String(40), nullable=True, default="Hoje")
    time = Column(String(20), nullable=True, default="14:00")
    status = Column(String(30), nullable=False, default="pendente")  # pendente, confirmado
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
