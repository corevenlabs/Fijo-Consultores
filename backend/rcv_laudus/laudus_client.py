"""Cliente de la API de Laudus (https://api.laudus.cl), una sesión por empresa (RUT).

Cuenta cada llamada: la cuota es de 2.000 llamadas al mes por RUT.
Nunca imprime ni guarda el token ni la clave.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Callable

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

BASE = "https://api.laudus.cl"


class ErrorLaudus(Exception):
    def __init__(self, estado: int, ruta: str, detalle):
        self.estado, self.ruta, self.detalle = estado, ruta, detalle
        super().__init__(f"Laudus {estado} en {ruta}: {str(detalle)[:400]}")

    @property
    def mes_bloqueado(self) -> bool:
        t = str(self.detalle).lower()
        return any(p in t for p in ("bloquead", "cerrad", "locked", "closed"))


class SesionLaudus:
    def __init__(self, usuario: str, clave: str, vatid: str, contar: Callable[[str, int], None] | None = None):
        self.usuario, self._clave, self.vatid = usuario, clave, vatid
        self._token: str | None = None
        self._vence = 0.0
        self._contar = contar or (lambda vatid, n: None)
        self.llamadas = 0

    # -- base -----------------------------------------------------------
    def _http(self, metodo: str, ruta: str, cuerpo=None, token: str | None = None):
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
        req.add_header("Accept", "application/json")
        if datos is not None:
            req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        self.llamadas += 1
        self._contar(self.vatid, 1)
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                texto = r.read().decode("utf-8", "replace")
                estado = r.status
        except urllib.error.HTTPError as e:
            estado, texto = e.code, e.read().decode("utf-8", "replace")
        except urllib.error.URLError as e:
            raise ErrorLaudus(0, ruta, f"sin conexión: {e}") from e
        try:
            resp = json.loads(texto) if texto else None
        except ValueError:
            resp = texto
        if estado >= 400:
            raise ErrorLaudus(estado, ruta, resp)
        return resp

    def login(self) -> None:
        resp = self._http(
            "POST",
            "/security/login",
            {"userName": self.usuario, "password": self._clave, "companyVATId": self.vatid},
        )
        self._token = resp.get("token") if isinstance(resp, dict) else None
        if not self._token:
            raise ErrorLaudus(401, "/security/login", "no se recibió token")
        self._vence = time.time() + 50 * 60  # se renueva antes de que venza (ver UserToken.expiration)

    def llamar(self, metodo: str, ruta: str, cuerpo=None):
        if not self._token or time.time() > self._vence:
            self.login()
        try:
            return self._http(metodo, ruta, cuerpo, self._token)
        except ErrorLaudus as e:
            if e.estado == 401:  # token vencido: un reintento
                self.login()
                return self._http(metodo, ruta, cuerpo, self._token)
            raise

    def listar(self, ruta: str, campos: list[str], filtros: list[dict] | None = None,
               orden: str | None = None, pagina: int = 1000) -> list[dict]:
        """POST .../list con paginación. Laudus exige orderBy cuando se usa limit."""
        filas: list[dict] = []
        offset = 0
        while True:
            cuerpo = {
                "fields": campos,
                "filterBy": filtros or [],
                "orderBy": [{"field": orden or campos[0], "direction": "ASC"}],
                "options": {"offset": offset, "limit": pagina},
            }
            resp = self.llamar("POST", ruta, cuerpo)
            lote = resp if isinstance(resp, list) else ((resp or {}).get("data") or [])
            filas.extend(lote)
            if len(lote) < pagina:
                return filas
            offset += pagina

    # -- consultas -------------------------------------------------------
    def tipos_documento(self) -> list[dict]:
        return self.listar("/system/docTypes/list", ["docTypeId", "name", "family"])

    def proveedores(self) -> list[dict]:
        return self.listar("/purchases/suppliers/list",
                           ["supplierId", "VATId", "legalName", "accountExpenditure.accountId"])

    def clientes(self) -> list[dict]:
        return self.listar("/sales/customers/list", ["customerId", "VATId", "legalName"])

    def compras_desde(self, desde: str, hasta: str) -> list[dict]:
        return self.listar(
            "/purchases/invoices/list",
            ["purchaseInvoiceId", "docType.docTypeId", "docNumber", "supplier.VATId", "issuedDate", "total"],
            [{"field": "issuedDate", "operator": ">=", "value": desde},
             {"field": "issuedDate", "operator": "<=", "value": hasta}],
            orden="purchaseInvoiceId",
        )

    def ventas_desde(self, desde: str, hasta: str) -> list[dict]:
        return self.listar(
            "/sales/invoices/list",
            ["salesInvoiceId", "docType.docTypeId", "docNumber", "customer.VATId", "issuedDate", "nullDoc"],
            [{"field": "issuedDate", "operator": ">=", "value": desde},
             {"field": "issuedDate", "operator": "<=", "value": hasta}],
            orden="salesInvoiceId",
        )

    def conciliacion(self, operacion: str, anio: int, mes: int):
        if operacion == "COMPRA":
            return self.llamar("GET", f"/purchases/invoices/reconciliation?year={anio}&month={mes}")
        return self.llamar("GET", f"/sales/invoices/reconciliation?year={anio}&month={mes}")

    # -- escritura -------------------------------------------------------
    def crear_proveedor(self, rut: str, razon_social: str) -> dict:
        return self.llamar("POST", "/purchases/suppliers",
                           {"VATId": rut, "legalName": razon_social[:100], "name": razon_social[:50]})

    def crear_clientes_bulk(self, clientes: list[dict]):
        return self.llamar("POST", "/sales/customers/bulk", clientes)

    def crear_compra(self, dto: dict) -> dict:
        return self.llamar("POST", "/purchases/invoices", dto)

    def crear_venta(self, dto: dict) -> dict:
        return self.llamar("POST", "/sales/invoices", dto)

    def total_asiento(self, journal_entry_id: int) -> float:
        """Suma del haber del asiento (lo que Laudus dejó como deuda total del documento)."""
        e = self.llamar("GET", f"/accounting/journal/entries/{journal_entry_id}") or {}
        return sum(float(l.get("credit") or 0) for l in e.get("lines") or [])

    def pagos_compra(self, id_: int):
        return self.llamar("GET", f"/purchases/invoices/{id_}/payments")

    def compras_pagadas(self, desde: str) -> set:
        """Ids de compras con pagos emitidos desde la fecha. (GET /purchases/invoices/{id}/payments
        falla en Laudus con 'Unknown view definition'; el listado de pagos sí funciona.)"""
        filas = self.listar("/purchases/payments/list",
                            ["paymentId", "purchaseInvoices.purchaseInvoiceId"],
                            [{"field": "issuedDate", "operator": ">=", "value": desde}], orden="paymentId")
        return {str(campo(f, "purchaseInvoices.purchaseInvoiceId")) for f in filas
                if campo(f, "purchaseInvoices.purchaseInvoiceId") is not None}

    def cobros_venta(self, id_: int):
        return self.llamar("GET", f"/sales/invoices/{id_}/receipts")

    def borrar_compra(self, id_: int):
        return self.llamar("DELETE", f"/purchases/invoices/{id_}")

    def borrar_venta(self, id_: int):
        return self.llamar("DELETE", f"/sales/invoices/{id_}")

    # -- ventas: Laudus no deja borrar una factura electrónica de venta, solo anularla
    def anular_venta(self, id_: str):
        doc = self.llamar("GET", f"/sales/invoices/{id_}")
        doc["nullDoc"] = True
        return self.llamar("PUT", f"/sales/invoices/{id_}", doc)

    def reactivar_venta(self, id_: str, dto: dict):
        """Reusa una venta anulada (mismo folio) con los datos del RCV."""
        return self.llamar("PUT", f"/sales/invoices/{id_}", {**dto, "salesInvoiceId": id_, "nullDoc": False})

    SKU_AFECTO, SKU_EXENTO = "RCV-AFECTO", "RCV-EXENTO"

    def preparar_ventas(self, bodega: str | None = None) -> dict:
        """Bodega y productos genéricos que Laudus exige en cada venta (se crean si faltan)."""
        if not bodega:
            bodegas = self.listar("/production/warehouses/list", ["warehouseId", "name"])
            if not bodegas:
                raise ErrorLaudus(422, "/production/warehouses/list", "la empresa no tiene bodegas en Laudus")
            bodega = bodegas[0]["warehouseId"]
        productos = {}
        for sku, desc, afecto in ((self.SKU_AFECTO, "Venta según RCV (afecta)", True),
                                  (self.SKU_EXENTO, "Venta según RCV (exenta)", False)):
            filas = self.listar("/production/products/list", ["productId", "sku"],
                                [{"field": "sku", "operator": "=", "value": sku}], orden="productId") or []
            if filas:
                productos[sku] = filas[0]["productId"]
                continue
            p = self.llamar("POST", "/production/products", {
                "sku": sku, "description": desc, "unitOfMeasure": "UN", "canBeSold": True, "canBePurchased": False,
                "allowFreeDescription": True, "allowUserChangePrices": True, "stockable": False,
                "applyGeneralVATRate": afecto, "VATRate": 19.0 if afecto else 0.0})
            productos[sku] = p["productId"]
        return {"bodega": bodega, "afecto": productos[self.SKU_AFECTO], "exento": productos[self.SKU_EXENTO]}


def campo(fila: dict, ruta: str):
    """Lee 'supplier.VATId' tanto anidado como aplanado ('supplier_VATId')."""
    if ruta in fila:
        return fila[ruta]
    plano = ruta.replace(".", "_")
    if plano in fila:
        return fila[plano]
    actual = fila
    for parte in ruta.split("."):
        if not isinstance(actual, dict):
            return None
        actual = actual.get(parte)
    return actual
