"""Estructuras de datos de la corrida."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date

COMPRA = "COMPRA"
VENTA = "VENTA"


@dataclass
class OtroImpuesto:
    codigo_sii: int
    monto: int
    tasa: float | None = None


@dataclass
class Documento:
    """Una línea del detalle del RCV, normalizada."""

    operacion: str            # COMPRA o VENTA
    tipo_doc: int             # código SII: 33, 34, 46, 56, 61, 43, ...
    rut_contraparte: str      # proveedor (compras) o comprador (ventas), formato 12345678-9
    razon_social: str
    folio: int
    fecha_emision: date
    periodo: str              # AAAAMM del RCV en que viene
    monto_exento: int = 0
    monto_neto: int = 0
    monto_iva: int = 0        # compras: IVA recuperable; ventas: IVA débito
    monto_total: int = 0
    iva_no_recuperable: int = 0
    codigo_iva_no_rec: int | None = None
    iva_uso_comun: int = 0
    neto_activo_fijo: int = 0
    iva_activo_fijo: int = 0
    iva_retenido: int = 0
    otros_impuestos: list[OtroImpuesto] = field(default_factory=list)
    tipo_doc_ref: int | None = None
    folio_ref: int | None = None
    fila: int = 0             # número de línea en el CSV, para los mensajes

    @property
    def llave(self) -> str:
        """Llave anti-duplicado.

        Compras: tipo + folio + RUT del proveedor (dos proveedores pueden usar el mismo folio).
        Ventas: tipo + folio (el folio lo emite la propia empresa y Laudus no permite repetirlo).
        """
        if self.operacion == "VENTA":
            return f"VENTA|{self.tipo_doc}|{self.folio}"
        return f"{self.operacion}|{self.tipo_doc}|{self.folio}|{self.rut_contraparte}"

    @property
    def es_activo_fijo(self) -> bool:
        return self.neto_activo_fijo > 0 or self.iva_activo_fijo > 0

    def a_dict(self) -> dict:
        d = asdict(self)
        d["fecha_emision"] = self.fecha_emision.isoformat()
        return d


@dataclass
class Cliente:
    """Cliente de Fijo: de dónde se descarga (SII) y dónde se carga (Laudus)."""

    rut_sii: str              # RUT con el que se entra al SII y del que se baja el RCV
    nombre: str
    laudus_vatid: str         # RUT de la empresa en Laudus (en local: la empresa de prueba)
    activo: bool = True


@dataclass
class ResultadoDoc:
    llave: str
    estado: str               # cargado | duplicado | rechazado | simulado | omitido
    mensaje: str = ""
    laudus_id: int | None = None


@dataclass
class Alerta:
    tipo: str                 # no_ejecutada | falla_sii | archivo | falla_laudus | diferencias | rechazados | cuota | impuestos
    cliente: str
    periodo: str
    mensaje: str
