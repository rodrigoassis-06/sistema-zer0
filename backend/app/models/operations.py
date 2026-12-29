import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Numeric, DateTime, ForeignKey, Text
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


class Quote(Base):
    __tablename__ = "quotes"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(30), nullable=False, default="ORC-001")
    customer_name = Column(String(160), nullable=False)
    customer_phone = Column(String(40), nullable=True)
    title = Column(String(200), nullable=False)
    items_json = Column(Text, nullable=False, default="[]")
    discount = Column(Numeric(12, 2), nullable=False, default=0)
    total_amount = Column(Numeric(12, 2), nullable=False, default=0)
    valid_until = Column(String(20), nullable=True)
    status = Column(String(30), nullable=False, default="enviado")  # rascunho, enviado, aprovado, recusado
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    sku = Column(String(60), nullable=True)
    category = Column(String(120), nullable=False, default="Insumos")
    unit = Column(String(20), nullable=False, default="un")
    quantity = Column(Integer, nullable=False, default=0)
    min_quantity = Column(Integer, nullable=False, default=5)
    unit_cost = Column(Numeric(12, 2), nullable=False, default=0)
    supplier_name = Column(String(160), nullable=True)
    status = Column(String(30), nullable=False, default="ativo")
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
