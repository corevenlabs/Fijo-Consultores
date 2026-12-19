"""Documento del RCV → cuerpo (DTO) para la API de Laudus.

Basado en PurchaseInvoiceDto / SalesInvoiceDto del swagger (ver laudus_api_fijo.md).
⚠ Por confirmar en la prueba de crear y borrar con el usuario de pruebas:
  - el formato de fiscalPeriod (máx. 7 caracteres: se asume 'AAAA-MM');
  - si monthlyPosition es obligatorio;
  - el detalle de VATDeduction (IVA no recuperable y uso común);
  - cómo quiere Laudus la venta (va por ítems) y que crearla NO emita un DTE.
Los códigos SII → docTypeId de Laudus vienen de config/tipos_documento.json.
"""
from __future__ import annotations

from .modelos import COMPRA, Documento

NOTA_CREDITO = {61, 60, 112}


class SinMapeo(Exception):
    """Tipo de documento sin equivalente configurado en Laudus."""


def _periodo_fiscal(periodo: str) -> str:
    return f"{periodo[:4]}-{periodo[4:]}"


def _impuestos(doc: Documento) -> list[dict]:
    return [
        {"SIICode": oi.codigo_sii, "amount": oi.monto, **({"rate": oi.tasa} if oi.tasa else {})}
        for oi in doc.otros_impuestos
    ]


def compra(doc: Documento, doc_type_id: int, supplier_id: int) -> dict:
    iva_total = doc.monto_iva + doc.iva_no_recuperable + doc.iva_uso_comun + doc.iva_activo_fijo
    dto = {
        "docType": {"docTypeId": doc_type_id},
        "docNumber": doc.folio,
        "supplier": {"supplierId": supplier_id},
        "issuedDate": f"{doc.fecha_emision.isoformat()}T00:00:00",
        "fiscalPeriod": _periodo_fiscal(doc.periodo),
        "nullDoc": False,
        "fixedAsset": doc.es_activo_fijo,
        "createAccounting": True,
        "totals": {
            "exempt": doc.monto_exento,
            "net": doc.monto_neto + doc.neto_activo_fijo,
            "VAT": iva_total,
            "total": doc.monto_total,
            "taxes": _impuestos(doc),
        },
    }
    if doc.iva_no_recuperable:
        dto["VATDeduction"] = {"deductible": False, "type": doc.codigo_iva_no_rec}
    elif doc.iva_uso_comun:
        dto["VATDeduction"] = {"deductible": True, "type": "USO_COMUN"}  # TODO: valor real del enum
    return dto


def venta(doc: Documento, doc_type_id: int, customer_id: int) -> dict:
    items = []
    if doc.monto_neto:
        items.append({"description": "Ventas afectas según RCV", "quantity": 1,
                      "unitPrice": doc.monto_neto, "VAT": 19})
    if doc.monto_exento:
        items.append({"description": "Ventas exentas según RCV", "quantity": 1,
                      "unitPrice": doc.monto_exento, "VAT": 0})
    dto = {
        "docType": {"docTypeId": doc_type_id},
        "docNumber": doc.folio,
        "customer": {"customerId": customer_id},
        "issuedDate": f"{doc.fecha_emision.isoformat()}T00:00:00",
        "nullDoc": False,
        "items": items,
        "totals": {"exempt": doc.monto_exento, "net": doc.monto_neto, "VAT": doc.monto_iva,
                   "total": doc.monto_total, "VATWithheld": doc.iva_retenido, "taxes": _impuestos(doc)},
    }
    return dto


def a_dto(doc: Documento, tipos: dict[str, int], contraparte_id: int) -> dict:
    clave = f"{doc.operacion}:{doc.tipo_doc}"
    doc_type_id = tipos.get(clave) or tipos.get(str(doc.tipo_doc))
    if not doc_type_id:
        raise SinMapeo(f"tipo {doc.tipo_doc} ({doc.operacion}) sin docTypeId en config/tipos_documento.json")
    if doc.operacion == COMPRA:
        return compra(doc, doc_type_id, contraparte_id)
    return venta(doc, doc_type_id, contraparte_id)
