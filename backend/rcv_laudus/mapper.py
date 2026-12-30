"""Documento del RCV → cuerpo (DTO) para la API de Laudus.

Basado en PurchaseInvoiceDto / SalesInvoiceDto del swagger (ver laudus_api_fijo.md).
Verificado con la empresa de prueba (22-12 y 30-12): fiscalPeriod 'AAAA-MM', ventas por ítems sin
emitir DTE, notas de crédito de venta, IVA no recuperable. Pendiente: IVA uso común (Eduardo).
Los códigos SII → docTypeId de Laudus vienen de config/tipos_documento.json.
"""
from __future__ import annotations

from .modelos import COMPRA, Documento

NOTA_CREDITO = {61, 60, 112}

# Casos que Laudus no acepta por API con los datos del RCV (verificado 30-12 con la empresa de prueba).
CARGA_MANUAL = {
    "COMPRA:61": "nota de crédito de compra: Laudus exige asignarla a una factura y el RCV no dice a cuál; "
                 "hay que cargarla a mano en Laudus",
    "COMPRA:914": "importación (DIN): Laudus exige un proveedor extranjero; hay que cargarla a mano en Laudus",
}


class SinMapeo(Exception):
    """Tipo de documento sin equivalente configurado en Laudus (o que se carga a mano)."""


def _periodo_fiscal(periodo: str) -> str:
    return f"{periodo[:4]}-{periodo[4:]}"


def _impuestos(doc: Documento) -> list[dict]:
    # Laudus solo registra los impuestos que la empresa tiene configurados (en la empresa de
    # prueba el 271 sí y el 27 no); la corrida revisa el asiento de estos documentos.
    return [
        {"SIICode": str(oi.codigo_sii), "amount": oi.monto, **({"rate": oi.tasa} if oi.tasa else {})}
        for oi in doc.otros_impuestos
    ]


def revisar_asiento(doc: Documento) -> bool:
    """True si conviene comparar el asiento de Laudus con el total del RCV: documentos con otros
    impuestos o cuyo total no es la suma de sus montos (p. ej. petróleo, código 28)."""
    if doc.operacion != COMPRA:
        return False
    suma = (doc.monto_exento + doc.monto_neto + doc.monto_iva + doc.iva_no_recuperable + doc.iva_uso_comun
            + sum(o.monto for o in doc.otros_impuestos))
    return bool(doc.otros_impuestos) or abs(suma - doc.monto_total) > 1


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
    # Laudus exige VATDeduction siempre (verificado 22-12). "S" = IVA recuperable; type es de 1 carácter.
    # IVA no recuperable: deductible False + código SII (1-9); Laudus deja todo el total como gasto
    # (verificado 30-12). IVA uso común: por ahora va como crédito completo ("S"), igual que hace
    # Laudus con "P"; falta confirmar con Eduardo cómo lo registra él.
    dto["VATDeduction"] = {"deductible": True, "type": "S"}
    if doc.iva_no_recuperable:
        dto["VATDeduction"] = {"deductible": False, "type": str(doc.codigo_iva_no_rec or "")[:1]}
    return dto


# Venta (verificado 22-12 con la empresa de prueba): Laudus exige bodega, fecha de
# vencimiento y un producto por ítem. Se usan dos productos genéricos (afecto/exento)
# y el IVA va como monto en el ítem; con eso Laudus calcula totales y crea el asiento.
VENTAS_POR_DEFECTO = {"bodega": "001", "afecto": 0, "exento": 0}


def venta(doc: Documento, doc_type_id: int, customer_id: int, cfg: dict | None = None) -> dict:
    cfg = cfg or VENTAS_POR_DEFECTO
    # Nota de crédito (verificado 30-12): cantidad e IVA negativos, motivo "3" (modifica montos)
    # y referencia a la factura que corrige; sin referencia Laudus la rechaza.
    nc = doc.tipo_doc in NOTA_CREDITO
    signo = -1 if nc else 1
    if nc and not (doc.tipo_doc_ref and doc.folio_ref):
        raise SinMapeo("nota de crédito sin documento de referencia en el RCV; hay que cargarla a mano en Laudus")
    items = []
    if doc.monto_neto:
        items.append({"product": {"productId": cfg["afecto"]}, "itemDescription": "Ventas afectas según RCV",
                      "quantity": signo, "unitPrice": doc.monto_neto, "VAT": signo * doc.monto_iva, "VATRate": 19,
                      "moveStock": False})
    if doc.monto_exento:
        items.append({"product": {"productId": cfg["exento"]}, "itemDescription": "Ventas exentas según RCV",
                      "quantity": signo, "unitPrice": doc.monto_exento, "VAT": 0, "VATRate": 0, "moveStock": False})
    fecha = f"{doc.fecha_emision.isoformat()}T00:00:00"
    extra = {}
    if nc:
        extra = {"referenceType": "3", "references": [{
            "docType": {"docTypeId": doc.tipo_doc_ref}, "document": str(doc.folio_ref), "code": "3",
            "description": "Según RCV"}]}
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
        **extra,
    }


def a_dto(doc: Documento, tipos: dict[str, int], contraparte_id: int, cfg_ventas: dict | None = None,
          cuenta_proveedor: int | None = None) -> dict:
    clave = f"{doc.operacion}:{doc.tipo_doc}"
    if clave in CARGA_MANUAL:
        raise SinMapeo(CARGA_MANUAL[clave])
    doc_type_id = tipos.get(clave) or tipos.get(str(doc.tipo_doc))
    if not doc_type_id:
        raise SinMapeo(f"tipo {doc.tipo_doc} ({doc.operacion}) sin docTypeId en config/tipos_documento.json")
    if doc.operacion == COMPRA:
        return compra(doc, doc_type_id, contraparte_id, cuenta_proveedor)
    return venta(doc, doc_type_id, contraparte_id, cfg_ventas)
