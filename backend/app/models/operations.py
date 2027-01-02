import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Numeric, Boolean, DateTime, ForeignKey, Text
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


class CashRegisterSession(Base):
    __tablename__ = "cash_register_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    opened_by = Column(String(120), nullable=False, default="Administrador")
    opened_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    closed_at = Column(DateTime, nullable=True)
    opening_balance = Column(Numeric(12, 2), nullable=False, default=0)
    closing_balance = Column(Numeric(12, 2), nullable=True)
    status = Column(String(20), nullable=False, default="aberto")  # aberto, fechado
    notes = Column(Text, nullable=True)


class CashMovement(Base):
    __tablename__ = "cash_movements"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(36), ForeignKey("cash_register_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(20), nullable=False, default="entrada")  # entrada, saida, sangria, suprimento
    payment_method = Column(String(30), nullable=False, default="PIX")
    description = Column(String(200), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class RecurringEntry(Base):
    __tablename__ = "recurring_entries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(180), nullable=False)
    type = Column(String(20), nullable=False, default="INCOME")  # INCOME, EXPENSE
    category = Column(String(120), nullable=False, default="Mensalidade")
    customer_name = Column(String(160), nullable=True)
    amount = Column(Numeric(12, 2), nullable=False, default=0)
    due_day = Column(Integer, nullable=False, default=10)
    payment_method = Column(String(30), nullable=False, default="PIX")
    status = Column(String(20), nullable=False, default="ativo")  # ativo, pausado
    last_generated_month = Column(String(10), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ClientPackage(Base):
    __tablename__ = "client_packages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_name = Column(String(160), nullable=False)
    service_name = Column(String(180), nullable=False)
    total_sessions = Column(Integer, nullable=False, default=10)
    used_sessions = Column(Integer, nullable=False, default=0)
    total_price = Column(Numeric(12, 2), nullable=False, default=0)
    expires_at = Column(String(20), nullable=True)
    status = Column(String(20), nullable=False, default="ativo")  # ativo, concluido
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class NpsReview(Base):
    __tablename__ = "nps_reviews"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(String(36), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_name = Column(String(160), nullable=False)
    service_name = Column(String(180), nullable=True)
    score = Column(Integer, nullable=False, default=5)  # 1 a 5
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class FinancialCategory(Base):
    __tablename__ = "financial_categories"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    type = Column(String(20), nullable=False, default="EXPENSE")  # INCOME, EXPENSE
    cost_center = Column(String(80), nullable=False, default="Operacional")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class PurchaseOrder(Base):
    """Ordens de Compra para Fornecedores com recebimento integrado ao Estoque e Financeiro."""
    __tablename__ = "purchase_orders"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(30), nullable=False, default="OC-001")
    supplier_name = Column(String(180), nullable=False)
    items_json = Column(Text, nullable=False, default="[]")
    total_amount = Column(Numeric(12, 2), nullable=False, default=0)
    expected_date = Column(String(20), nullable=True)
    status = Column(String(20), nullable=False, default="pendente")  # pendente, recebida, cancelada
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AuditLog(Base):
    """Log de Auditoria Global (Governança & LGPD): registra ações críticas por usuário."""
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), nullable=True)
    user_name = Column(String(150), nullable=False, default="Sistema")
    action = Column(String(40), nullable=False)  # CREATE, UPDATE, DELETE, CANCEL, IMPORT, BACKUP, PASSWORD_CHANGE
    entity = Column(String(80), nullable=False)  # Financeiro, Nota Fiscal, Estoque, Usuário, Backup LGPD
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ServiceOrder(Base):
    """Ordem de Serviço (OS) com laudo técnico, peças, status e assinatura digital na tela."""
    __tablename__ = "service_orders"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(30), nullable=False, index=True)
    customer_name = Column(String(160), nullable=False)
    customer_phone = Column(String(40), nullable=True)
    equipment_subject = Column(String(180), nullable=False)
    defect_reported = Column(Text, nullable=True)
    work_performed = Column(Text, nullable=True)
    parts_used = Column(Text, nullable=True)
    technician_name = Column(String(120), nullable=True)
    total_amount = Column(Numeric(12, 2), nullable=False, default=0)
    status = Column(String(30), nullable=False, default="aberta")  # aberta, em_andamento, aguardando_peca, concluida, cancelada
    signature_data = Column(Text, nullable=True)  # data:image/png;base64,...
    signed_by = Column(String(140), nullable=True)
    signed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ScheduleBlock(Base):
    """Bloqueio de horários na agenda (Almoço, Feriado, Reunião, Folga, Manutenção)."""
    __tablename__ = "schedule_blocks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(140), nullable=False)
    block_date = Column(String(12), nullable=False, index=True)  # YYYY-MM-DD
    start_time = Column(String(8), nullable=False, default="00:00")  # HH:MM
    end_time = Column(String(8), nullable=False, default="23:59")  # HH:MM
    all_day = Column(Boolean, nullable=False, default=False)
    professional_name = Column(String(120), nullable=True)  # vazio = bloqueia agenda inteira
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
