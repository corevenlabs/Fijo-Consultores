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
            lote = resp if isinstance(resp, list) else (resp or {}).get("data", [])
            filas.extend(lote)
            if len(lote) < pagina:
                return filas
            offset += pagina

    # -- consultas -------------------------------------------------------
    def tipos_documento(self) -> list[dict]:
        return self.listar("/system/docTypes/list", ["docTypeId", "name", "family"])

    def proveedores(self) -> list[dict]:
        return self.listar("/purchases/suppliers/list", ["supplierId", "VATId", "legalName", "accountExpenditure"])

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
            ["salesInvoiceId", "docType.docTypeId", "docNumber", "customer.VATId", "issuedDate"],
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

    def pagos_compra(self, id_: int):
        return self.llamar("GET", f"/purchases/invoices/{id_}/payments")

    def cobros_venta(self, id_: int):
        return self.llamar("GET", f"/sales/invoices/{id_}/receipts")

    def borrar_compra(self, id_: int):
        return self.llamar("DELETE", f"/purchases/invoices/{id_}")

    def borrar_venta(self, id_: int):
        return self.llamar("DELETE", f"/sales/invoices/{id_}")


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
