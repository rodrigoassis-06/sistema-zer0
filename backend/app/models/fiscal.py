import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Numeric, Text, DateTime, ForeignKey
from app.core.database import Base


class FiscalProfile(Base):
    """Parametrização tributária e dados fiscais da empresa (Simples Nacional / Lucro Presumido / MEI)."""
    __tablename__ = "fiscal_profiles"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    cnpj = Column(String(30), nullable=False, default="12.345.678/0001-90")
    razao_social = Column(String(200), nullable=False, default="Empresa Modelo Demo LTDA")
    inscricao_estadual = Column(String(40), nullable=True, default="ISENTO")
    inscricao_municipal = Column(String(40), nullable=True, default="")
    tax_regime = Column(String(30), nullable=False, default="simples_nacional")  # simples_nacional, lucro_presumido, mei
    cnae = Column(String(20), nullable=True, default="6209-1/00")
    ibge_city_code = Column(String(15), nullable=True, default="3550308")
    default_cfop = Column(String(10), nullable=False, default="5102")
    default_ncm = Column(String(15), nullable=False, default="00000000")
    default_csosn = Column(String(10), nullable=False, default="102")
    default_iss_rate = Column(Numeric(5, 2), nullable=False, default=2.00)
    default_lc116_code = Column(String(15), nullable=False, default="14.01")
    environment = Column(String(20), nullable=False, default="homologacao")  # homologacao, producao
    provider = Column(String(30), nullable=False, default="simulacao")  # simulacao, focus_nfe, nuvem_fiscal
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class FiscalInvoice(Base):
    """Documentos Fiscais Eletrônicos emitidos (NF-e, NFC-e, NFS-e)."""
    __tablename__ = "fiscal_invoices"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type = Column(String(10), nullable=False, default="NFSE")  # NFE, NFCE, NFSE
    number = Column(Integer, nullable=False, default=1)
    series = Column(String(10), nullable=False, default="1")
    access_key = Column(String(60), nullable=False, index=True)
    customer_name = Column(String(180), nullable=False)
    customer_document = Column(String(30), nullable=True, default="")
    items_json = Column(Text, nullable=False, default="[]")
    total_amount = Column(Numeric(12, 2), nullable=False, default=0)
    estimated_tax_amount = Column(Numeric(12, 2), nullable=False, default=0)
    tax_regime = Column(String(30), nullable=False, default="simples_nacional")
    status = Column(String(20), nullable=False, default="autorizada")  # rascunho, autorizada, cancelada
    xml_content = Column(Text, nullable=True)
    provider_ref = Column(String(120), nullable=True)
    notes = Column(Text, nullable=True)
    issued_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
