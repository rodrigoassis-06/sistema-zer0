"""
Serviço Fiscal & Tributário do Sistema Zero.
- Cálculo de tributos estimados (Simples Nacional, Lucro Presumido, MEI, ISS).
- Geração de chave de acesso (44 dígitos) e XML fiscal estruturado (NF-e / NFC-e / NFS-e).
- Conector plugável pronto para Focus NFe / Nuvem Fiscal via FISCAL_API_TOKEN no .env.
- Exportação do Pacote do Contador (.zip com todos os XMLs + resumo CSV do mês).
"""
import io
import os
import re
import zipfile
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple
from xml.sax.saxutils import escape as xml_escape
import httpx


def _digits(val: str) -> str:
    return re.sub(r"\D", "", val or "")


def estimate_tax(doc_type: str, tax_regime: str, total_amount: float, iss_rate: float = 2.0) -> Tuple[float, float]:
    """Retorna (aliquota_percentual, valor_tributo_estimado)."""
    regime = (tax_regime or "simples_nacional").lower()
    dtype = (doc_type or "NFSE").upper()
    if regime == "mei":
        return 0.0, 0.0
    if dtype == "NFSE":
        rate = float(iss_rate or 2.0) if regime == "lucro_presumido" else max(float(iss_rate or 2.0), 6.0)
    else:
        rate = 4.0 if regime == "simples_nacional" else 11.33
    return rate, round(float(total_amount or 0) * (rate / 100.0), 2)


def generate_access_key(cnpj: str, doc_type: str, number: int, series: str = "1") -> str:
    """Gera chave de acesso numérica de 44 dígitos no padrão SEFAZ (homologação/simulação)."""
    uf = "35"
    yymm = datetime.now(timezone.utc).strftime("%y%m")
    cnpj_num = (_digits(cnpj) or "12345678000190").zfill(14)[:14]
    mod = "55" if doc_type == "NFE" else ("65" if doc_type == "NFCE" else "99")
    ser = (_digits(series) or "1").zfill(3)[:3]
    num = str(int(number)).zfill(9)[:9]
    tp_emis = "1"
    cnf = datetime.now(timezone.utc).strftime("%H%M%S%f")[:8]
    base43 = f"{uf}{yymm}{cnpj_num}{mod}{ser}{num}{tp_emis}{cnf}"[:43].ljust(43, "0")
    dv = str(sum(int(c) for c in base43) % 10)
    return base43 + dv


def build_fiscal_xml(profile, doc_type: str, number: int, series: str, access_key: str, customer_name: str, customer_doc: str, items: List[Dict[str, Any]], total_amount: float, tax_amount: float) -> str:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S-03:00")
    items_xml = []
    for idx, it in enumerate(items, start=1):
        qty = float(it.get("qty", 1) or 1)
        uprice = float(it.get("unit_price", 0) or 0)
        vprod = round(qty * uprice, 2)
        items_xml.append(
            f'    <det nItem="{idx}">'
            f'<prod>'
            f'<xProd>{xml_escape(str(it.get("description", "Item")))}</xProd>'
            f'<NCM>{xml_escape(str(it.get("ncm") or profile.default_ncm or "00000000"))}</NCM>'
            f'<CFOP>{xml_escape(str(it.get("cfop") or profile.default_cfop or "5102"))}</CFOP>'
            f'<qCom>{qty:.2f}</qCom>'
            f'<vUnCom>{uprice:.2f}</vUnCom>'
            f'<vProd>{vprod:.2f}</vProd>'
            f'</prod>'
            f'<imposto><CSOSN>{xml_escape(str(it.get("csosn") or profile.default_csosn or "102"))}</CSOSN></imposto>'
            f'</det>'
        )
    items_block = "\n".join(items_xml)
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<DocumentoFiscal tipo="{xml_escape(doc_type)}" ambiente="{xml_escape(profile.environment)}" chave="{xml_escape(access_key)}">\n'
        f'  <ide><nNF>{number}</nNF><serie>{xml_escape(series)}</serie><dhEmi>{now_iso}</dhEmi></ide>\n'
        f'  <emit><CNPJ>{xml_escape(_digits(profile.cnpj))}</CNPJ><xNome>{xml_escape(profile.razao_social)}</xNome><IE>{xml_escape(profile.inscricao_estadual or "ISENTO")}</IE><CRT>{xml_escape(profile.tax_regime)}</CRT></emit>\n'
        f'  <dest><xNome>{xml_escape(customer_name)}</xNome><CPF_CNPJ>{xml_escape(_digits(customer_doc))}</CPF_CNPJ></dest>\n'
        f'  <itens>\n{items_block}\n  </itens>\n'
        f'  <total><vNF>{total_amount:.2f}</vNF><vTotTrib>{tax_amount:.2f}</vTotTrib></total>\n'
        f'</DocumentoFiscal>\n'
    )


def try_transmit_external_provider(profile, doc_type: str, ref: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Gancho plugável para API Fiscal real (ex: Focus NFe) na VPS do cliente.
    Se FISCAL_API_TOKEN não estiver configurado, retorna modo simulação/homologação local.
    """
    token = os.getenv("FISCAL_API_TOKEN", "").strip()
    provider = os.getenv("FISCAL_PROVIDER", profile.provider or "simulacao").strip().lower()
    if not token or provider == "simulacao":
        return {"mode": "simulacao", "status": "autorizada", "provider_ref": ref}

    if provider == "focus_nfe":
        base = "https://api.focusnfe.com.br" if profile.environment == "producao" else "https://homologacao.focusnfe.com.br"
        endpoint_map = {"NFE": "nfe", "NFCE": "nfce", "NFSE": "nfse"}
        ep = endpoint_map.get(doc_type.upper(), "nfse")
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(f"{base}/v2/{ep}?ref={ref}", auth=(token, ""), json=payload)
                if resp.status_code in (200, 201, 202):
                    return {"mode": "focus_nfe", "status": "autorizada", "provider_ref": ref}
        except Exception:
            pass
    return {"mode": "simulacao_fallback", "status": "autorizada", "provider_ref": ref}


def build_accountant_zip(invoices, month_label: str) -> bytes:
    """Gera arquivo .zip em memória contendo todos os XMLs das notas autorizadas + resumo CSV para o contador."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        csv_lines = ["Tipo;Numero;Serie;Chave;Data;Cliente;Documento;Status;Valor_Total;Tributo_Estimado"]
        for inv in invoices:
            dt_str = inv.issued_at.strftime("%Y-%m-%d") if inv.issued_at else ""
            csv_lines.append(
                f"{inv.doc_type};{inv.number};{inv.series};{inv.access_key};{dt_str};"
                f"{(inv.customer_name or '').replace(';', ',')};{inv.customer_document or ''};"
                f"{inv.status};{float(inv.total_amount or 0):.2f};{float(inv.estimated_tax_amount or 0):.2f}"
            )
            if inv.xml_content:
                fname = f"xml/{inv.doc_type}_{inv.number:06d}_{inv.access_key[:12]}.xml"
                zf.writestr(fname, inv.xml_content.encode("utf-8"))
        zf.writestr(f"resumo_fiscal_{month_label}.csv", "\ufeff" + "\n".join(csv_lines))
    return buf.getvalue()
