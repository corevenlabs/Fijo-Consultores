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


def compra(doc: Documento, doc_type_id: int, supplier_id: int, cuenta_id: int | None = None) -> dict:
    iva_total = doc.monto_iva + doc.iva_no_recuperable + doc.iva_uso_comun + doc.iva_activo_fijo
    dto = {
        "docType": {"docTypeId": doc_type_id},
        "docNumber": doc.folio,
        "supplier": {"supplierId": supplier_id},
        "issuedDate": f"{doc.fecha_emision.isoformat()}T00:00:00",
        "fiscalPeriod": _periodo_fiscal(doc.periodo),
        "dueDate": f"{doc.fecha_emision.isoformat()}T00:00:00",
        "description": f"Compra según RCV {doc.periodo[4:]}/{doc.periodo[:4]}",  # "Concepto" (obligatorio)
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
    # Con la cuenta del proveedor en la factura Laudus genera el asiento (verificado 22-12);
    # sin cuenta la compra se carga igual, sin asiento, y el proveedor queda "sin cuenta" en el panel.
    if cuenta_id:
        dto["account"] = {"accountId": cuenta_id}
    # Laudus exige VATDeduction siempre (verificado 22-12). "S" = IVA recuperable.
    dto["VATDeduction"] = {"deductible": True, "type": "S"}
    if doc.iva_no_recuperable:
        dto["VATDeduction"] = {"deductible": False, "type": str(doc.codigo_iva_no_rec or "")}  # TODO: confirmar enum
    elif doc.iva_uso_comun:
        dto["VATDeduction"] = {"deductible": True, "type": "USO_COMUN"}  # TODO: valor real del enum
    return dto


# Venta (verificado 22-12 con la empresa de prueba): Laudus exige bodega, fecha de
# vencimiento y un producto por ítem. Se usan dos productos genéricos (afecto/exento)
# y el IVA va como monto en el ítem; con eso Laudus calcula totales y crea el asiento.
VENTAS_POR_DEFECTO = {"bodega": "001", "afecto": 0, "exento": 0}


def venta(doc: Documento, doc_type_id: int, customer_id: int, cfg: dict | None = None) -> dict:
    cfg = cfg or VENTAS_POR_DEFECTO
    items = []
    if doc.monto_neto:
        items.append({"product": {"productId": cfg["afecto"]}, "itemDescription": "Ventas afectas según RCV",
                      "quantity": 1, "unitPrice": doc.monto_neto, "VAT": doc.monto_iva, "VATRate": 19,
                      "moveStock": False})
    if doc.monto_exento:
        items.append({"product": {"productId": cfg["exento"]}, "itemDescription": "Ventas exentas según RCV",
                      "quantity": 1, "unitPrice": doc.monto_exento, "VAT": 0, "VATRate": 0, "moveStock": False})
    fecha = f"{doc.fecha_emision.isoformat()}T00:00:00"
    return {
        "docType": {"docTypeId": doc_type_id},
        "docNumber": doc.folio,
        "customer": {"customerId": customer_id},
        "warehouse": {"warehouseId": cfg["bodega"]},
        "issuedDate": fecha,
        "dueDate": fecha,
        "nullDoc": False,
        "createAccounting": True,
        "items": items,
    }


def a_dto(doc: Documento, tipos: dict[str, int], contraparte_id: int, cfg_ventas: dict | None = None,
          cuenta_proveedor: int | None = None) -> dict:
    clave = f"{doc.operacion}:{doc.tipo_doc}"
    doc_type_id = tipos.get(clave) or tipos.get(str(doc.tipo_doc))
    if not doc_type_id:
        raise SinMapeo(f"tipo {doc.tipo_doc} ({doc.operacion}) sin docTypeId en config/tipos_documento.json")
    if doc.operacion == COMPRA:
        return compra(doc, doc_type_id, contraparte_id, cuenta_proveedor)
    return venta(doc, doc_type_id, contraparte_id, cfg_ventas)
