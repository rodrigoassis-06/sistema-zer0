import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models.user import User
from app.models.tenant import Tenant
from app.models.fiscal import FiscalProfile, FiscalInvoice
from app.models.operations import AuditLog
from app.services.fiscal_service import (
    estimate_tax,
    generate_access_key,
    build_fiscal_xml,
    try_transmit_external_provider,
    build_accountant_zip,
)

router = APIRouter(prefix="/fiscal", tags=["Módulo Fiscal & Tributário"])


def _get_or_create_profile(db: Session, tenant_id: str) -> FiscalProfile:
    prof = db.query(FiscalProfile).filter(FiscalProfile.tenant_id == tenant_id).first()
    if not prof:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        prof = FiscalProfile(
            tenant_id=tenant_id,
            cnpj=(tenant.document if tenant and tenant.document else "12.345.678/0001-90"),
            razao_social=(tenant.name if tenant else "Empresa Modelo Demo"),
        )
        db.add(prof)
        db.commit()
        db.refresh(prof)
    return prof


def _serialize_profile(p: FiscalProfile):
    return {
        "cnpj": p.cnpj,
        "razao_social": p.razao_social,
        "inscricao_estadual": p.inscricao_estadual or "",
        "inscricao_municipal": p.inscricao_municipal or "",
        "tax_regime": p.tax_regime,
        "cnae": p.cnae or "",
        "ibge_city_code": p.ibge_city_code or "",
        "default_cfop": p.default_cfop,
        "default_ncm": p.default_ncm,
        "default_csosn": p.default_csosn,
        "default_iss_rate": float(p.default_iss_rate or 2.0),
        "default_lc116_code": p.default_lc116_code,
        "environment": p.environment,
        "provider": p.provider,
    }


def _serialize_invoice(inv: FiscalInvoice):
    try:
        items = json.loads(inv.items_json or "[]")
    except Exception:
        items = []
    return {
        "id": inv.id,
        "doc_type": inv.doc_type,
        "number": inv.number,
        "series": inv.series,
        "access_key": inv.access_key,
        "customer_name": inv.customer_name,
        "customer_document": inv.customer_document or "",
        "items": items,
        "total_amount": float(inv.total_amount or 0),
        "estimated_tax_amount": float(inv.estimated_tax_amount or 0),
        "tax_regime": inv.tax_regime,
        "status": inv.status,
        "notes": inv.notes or "",
        "issued_at": inv.issued_at.strftime("%d/%m/%Y %H:%M") if inv.issued_at else "",
        "issued_month": inv.issued_at.strftime("%Y-%m") if inv.issued_at else "",
    }


class FiscalProfileIn(BaseModel):
    cnpj: str
    razao_social: str
    inscricao_estadual: Optional[str] = "ISENTO"
    inscricao_municipal: Optional[str] = ""
    tax_regime: str = "simples_nacional"
    cnae: Optional[str] = ""
    ibge_city_code: Optional[str] = "3550308"
    default_cfop: str = "5102"
    default_ncm: str = "00000000"
    default_csosn: str = "102"
    default_iss_rate: float = 2.0
    default_lc116_code: str = "14.01"
    environment: str = "homologacao"
    provider: str = "simulacao"


class FiscalItemIn(BaseModel):
    description: str
    qty: float = 1.0
    unit_price: float = 0.0
    ncm: Optional[str] = None
    cfop: Optional[str] = None
    csosn: Optional[str] = None


class FiscalInvoiceIn(BaseModel):
    doc_type: str = "NFSE"  # NFE, NFCE, NFSE
    customer_name: str
    customer_document: Optional[str] = ""
    items: List[FiscalItemIn]
    notes: Optional[str] = ""


@router.get("/profile")
def get_fiscal_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    return _serialize_profile(_get_or_create_profile(db, current_user.tenant_id))


@router.put("/profile")
def update_fiscal_profile(
    payload: FiscalProfileIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    p = _get_or_create_profile(db, current_user.tenant_id)
    p.cnpj = payload.cnpj.strip()
    p.razao_social = payload.razao_social.strip()
    p.inscricao_estadual = (payload.inscricao_estadual or "ISENTO").strip()
    p.inscricao_municipal = (payload.inscricao_municipal or "").strip()
    p.tax_regime = payload.tax_regime if payload.tax_regime in ("simples_nacional", "lucro_presumido", "mei") else "simples_nacional"
    p.cnae = (payload.cnae or "").strip()
    p.ibge_city_code = (payload.ibge_city_code or "3550308").strip()
    p.default_cfop = (payload.default_cfop or "5102").strip()
    p.default_ncm = (payload.default_ncm or "00000000").strip()
    p.default_csosn = (payload.default_csosn or "102").strip()
    p.default_iss_rate = Decimal(str(max(0.0, min(20.0, float(payload.default_iss_rate or 0)))))
    p.default_lc116_code = (payload.default_lc116_code or "14.01").strip()
    p.environment = "producao" if payload.environment == "producao" else "homologacao"
    p.provider = payload.provider if payload.provider in ("simulacao", "focus_nfe", "nuvem_fiscal") else "simulacao"
    p.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(p)
    return _serialize_profile(p)


@router.get("/invoices")
def list_fiscal_invoices(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    prof = _get_or_create_profile(db, current_user.tenant_id)
    rows = (
        db.query(FiscalInvoice)
        .filter(FiscalInvoice.tenant_id == current_user.tenant_id)
        .order_by(FiscalInvoice.created_at.desc())
        .all()
    )
    authorized = [r for r in rows if r.status == "autorizada"]
    return {
        "profile": _serialize_profile(prof),
        "summary": {
            "total_authorized": len(authorized),
            "total_volume": round(sum(float(r.total_amount or 0) for r in authorized), 2),
            "total_estimated_tax": round(sum(float(r.estimated_tax_amount or 0) for r in authorized), 2),
        },
        "invoices": [_serialize_invoice(r) for r in rows],
    }


@router.post("/invoices", status_code=status.HTTP_201_CREATED)
def issue_fiscal_invoice(
    payload: FiscalInvoiceIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Adicione pelo menos um item ou serviço na nota fiscal.")
    prof = _get_or_create_profile(db, current_user.tenant_id)
    dtype = payload.doc_type.upper()
    if dtype not in ("NFE", "NFCE", "NFSE"):
        dtype = "NFSE"

    last = (
        db.query(FiscalInvoice)
        .filter(FiscalInvoice.tenant_id == current_user.tenant_id, FiscalInvoice.doc_type == dtype)
        .order_by(FiscalInvoice.number.desc())
        .first()
    )
    next_num = (last.number + 1) if last else 1
    items_dicts = [
        {
            "description": i.description.strip(),
            "qty": float(i.qty or 1),
            "unit_price": float(i.unit_price or 0),
            "ncm": i.ncm or prof.default_ncm,
            "cfop": i.cfop or prof.default_cfop,
            "csosn": i.csosn or prof.default_csosn,
        }
        for i in payload.items
        if i.description.strip()
    ]
    total_amt = round(sum(x["qty"] * x["unit_price"] for x in items_dicts), 2)
    if total_amt <= 0:
        raise HTTPException(status_code=400, detail="O valor total da nota fiscal deve ser maior que zero.")

    _, tax_amt = estimate_tax(dtype, prof.tax_regime, total_amt, float(prof.default_iss_rate or 2.0))
    access_key = generate_access_key(prof.cnpj, dtype, next_num, "1")
    xml_str = build_fiscal_xml(
        prof, dtype, next_num, "1", access_key,
        payload.customer_name.strip(), payload.customer_document or "",
        items_dicts, total_amt, tax_amt,
    )
    ref = f"{dtype}-{next_num:06d}"
    tx_res = try_transmit_external_provider(prof, dtype, ref, {"customer": payload.customer_name, "total": total_amt})

    inv = FiscalInvoice(
        tenant_id=current_user.tenant_id,
        doc_type=dtype,
        number=next_num,
        series="1",
        access_key=access_key,
        customer_name=payload.customer_name.strip(),
        customer_document=(payload.customer_document or "").strip(),
        items_json=json.dumps(items_dicts, ensure_ascii=False),
        total_amount=Decimal(str(total_amt)),
        estimated_tax_amount=Decimal(str(tax_amt)),
        tax_regime=prof.tax_regime,
        status=tx_res.get("status", "autorizada"),
        xml_content=xml_str,
        provider_ref=tx_res.get("provider_ref", ref),
        notes=(payload.notes or "").strip(),
    )
    db.add(inv)
    db.add(AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        user_name=current_user.name,
        action="ISSUE",
        entity="Nota Fiscal",
        details=f"Emitiu {dtype} #{next_num:06d} para {payload.customer_name.strip()} (R$ {total_amt:.2f})",
    ))
    db.commit()
    db.refresh(inv)
    return _serialize_invoice(inv)


@router.post("/invoices/{invoice_id}/cancel")
def cancel_fiscal_invoice(
    invoice_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    inv = db.query(FiscalInvoice).filter(FiscalInvoice.id == invoice_id, FiscalInvoice.tenant_id == current_user.tenant_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Nota fiscal não encontrada")
    inv.status = "cancelada"
    db.add(AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        user_name=current_user.name,
        action="CANCEL",
        entity="Nota Fiscal",
        details=f"Cancelou {inv.doc_type} #{inv.number:06d} ({inv.customer_name})",
    ))
    db.commit()
    db.refresh(inv)
    return _serialize_invoice(inv)


@router.get("/invoices/{invoice_id}/xml")
def download_fiscal_xml(
    invoice_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    inv = db.query(FiscalInvoice).filter(FiscalInvoice.id == invoice_id, FiscalInvoice.tenant_id == current_user.tenant_id).first()
    if not inv or not inv.xml_content:
        raise HTTPException(status_code=404, detail="XML não encontrado")
    fname = f"{inv.doc_type}_{inv.number:06d}.xml"
    return Response(
        content=inv.xml_content.encode("utf-8"),
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/accountant-pack")
def download_accountant_pack(
    month: Optional[str] = Query(default=None, description="Formato YYYY-MM"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["ADMIN"])),
):
    target_month = month or datetime.now(timezone.utc).strftime("%Y-%m")
    rows = (
        db.query(FiscalInvoice)
        .filter(FiscalInvoice.tenant_id == current_user.tenant_id)
        .order_by(FiscalInvoice.created_at.asc())
        .all()
    )
    if month:
        rows = [r for r in rows if r.issued_at and r.issued_at.strftime("%Y-%m") == month]
    zip_bytes = build_accountant_zip(rows, target_month)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="pacote_contador_{target_month}.zip"'},
    )
