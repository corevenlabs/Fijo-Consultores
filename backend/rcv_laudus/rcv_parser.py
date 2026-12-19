"""Lectura del "detalle" del Registro de Compras y Ventas (CSV del SII).

El SII entrega un CSV separado por ';'. Las columnas se buscan por nombre
(sin mayúsculas, tildes ni espacios), así que un cambio de orden no rompe nada.
Los nombres de columna están tomados del formato conocido del SII y deben
confirmarse con archivos reales (los de Orlando y los de Eduardo).
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from datetime import date, datetime

from .modelos import COMPRA, VENTA, Documento, OtroImpuesto


class ErrorArchivo(Exception):
    """El archivo no se puede leer como RCV (formato, columnas o período)."""


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", t.lower())


# campo interno -> nombres posibles de la columna (ya normalizados con _norm)
COLUMNAS_COMUNES = {
    "tipo_doc": ["tipodoc", "tipodocto"],
    "folio": ["folio"],
    "fecha_emision": ["fechadocto", "fechadocumento", "fechaemision"],
    "monto_exento": ["montoexento"],
    "monto_neto": ["montoneto"],
    "monto_total": ["montototal"],
    "codigo_otro_imp": ["codigootroimpuesto", "codigootroimp"],
    "valor_otro_imp": ["valorotroimpuesto", "valorotroimp"],
    "tasa_otro_imp": ["tasaotroimpuesto", "tasaotroimp"],
}
COLUMNAS_COMPRA = {
    "rut": ["rutproveedor"],
    "razon_social": ["razonsocial"],
    "monto_iva": ["montoivarecuperable"],
    "iva_no_recuperable": ["montoivanorecuperable"],
    "codigo_iva_no_rec": ["codigoivanorec", "codigoivanorecuperable"],
    "neto_activo_fijo": ["montonetoactivofijo"],
    "iva_activo_fijo": ["ivaactivofijo"],
    "iva_uso_comun": ["ivausocomun"],
}
COLUMNAS_VENTA = {
    "rut": ["rutcliente"],
    "razon_social": ["razonsocial"],
    "monto_iva": ["montoiva"],
    "iva_retenido": ["ivaretenidototal"],
    "tipo_doc_ref": ["tipodoctoreferencia"],
    "folio_ref": ["foliodoctoreferencia"],
}
OBLIGATORIAS = ["tipo_doc", "folio", "fecha_emision", "rut", "monto_total"]


def _entero(valor: str) -> int:
    v = (valor or "").strip().replace(".", "").replace(",", ".")
    if not v:
        return 0
    try:
        return int(round(float(v)))
    except ValueError as e:
        raise ValueError(f"monto no numérico: {valor!r}") from e


def _fecha(valor: str) -> date:
    v = (valor or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"fecha no reconocida: {valor!r}")


def _rut(valor: str) -> str:
    v = (valor or "").strip().upper().replace(".", "").replace(" ", "")
    if "-" not in v and len(v) > 1:
        v = f"{v[:-1]}-{v[-1]}"
    return v


def _mapear_columnas(encabezado: list[str], operacion: str) -> dict[str, int]:
    normal = [_norm(c) for c in encabezado]
    esperado = dict(COLUMNAS_COMUNES)
    esperado.update(COLUMNAS_COMPRA if operacion == COMPRA else COLUMNAS_VENTA)
    indice: dict[str, int] = {}
    for campo, alias in esperado.items():
        for a in alias:
            if a in normal:
                indice[campo] = normal.index(a)
                break
    faltan = [c for c in OBLIGATORIAS if c not in indice]
    if faltan:
        raise ErrorArchivo(f"faltan columnas {faltan} en el encabezado: {encabezado}")
    return indice


def detectar_operacion(encabezado: list[str]) -> str:
    normal = {_norm(c) for c in encabezado}
    if "rutproveedor" in normal:
        return COMPRA
    if "rutcliente" in normal:
        return VENTA
    raise ErrorArchivo("no se reconoce si el archivo es de compras o de ventas")


def leer_rcv(texto: str, periodo: str, operacion: str | None = None) -> tuple[list[Documento], list[str]]:
    """Convierte el CSV en documentos. Devuelve (documentos, errores por fila).

    Una fila con error no detiene la lectura: se informa y se sigue.
    """
    texto = texto.lstrip("﻿")
    lineas = [l for l in texto.splitlines() if l.strip()]
    if not lineas:
        return [], []
    lector = csv.reader(io.StringIO("\n".join(lineas)), delimiter=";")
    encabezado = next(lector)
    op = operacion or detectar_operacion(encabezado)
    idx = _mapear_columnas(encabezado, op)

    def col(fila: list[str], campo: str) -> str:
        i = idx.get(campo)
        return fila[i] if i is not None and i < len(fila) else ""

    docs: list[Documento] = []
    errores: list[str] = []
    for n, fila in enumerate(lector, start=2):
        if not any(c.strip() for c in fila):
            continue
        try:
            otros = []
            cod = col(fila, "codigo_otro_imp").strip()
            if cod and cod != "0":
                otros.append(
                    OtroImpuesto(
                        codigo_sii=int(cod),
                        monto=_entero(col(fila, "valor_otro_imp")),
                        tasa=float(col(fila, "tasa_otro_imp").replace(",", ".") or 0) or None,
                    )
                )
            ref_tipo = col(fila, "tipo_doc_ref").strip()
            ref_folio = col(fila, "folio_ref").strip()
            cod_nr = col(fila, "codigo_iva_no_rec").strip()
            docs.append(
                Documento(
                    operacion=op,
                    tipo_doc=int(col(fila, "tipo_doc")),
                    rut_contraparte=_rut(col(fila, "rut")),
                    razon_social=col(fila, "razon_social").strip(),
                    folio=int(col(fila, "folio")),
                    fecha_emision=_fecha(col(fila, "fecha_emision")),
                    periodo=periodo,
                    monto_exento=_entero(col(fila, "monto_exento")),
                    monto_neto=_entero(col(fila, "monto_neto")),
                    monto_iva=_entero(col(fila, "monto_iva")),
                    monto_total=_entero(col(fila, "monto_total")),
                    iva_no_recuperable=_entero(col(fila, "iva_no_recuperable")),
                    codigo_iva_no_rec=int(cod_nr) if cod_nr and cod_nr != "0" else None,
                    iva_uso_comun=_entero(col(fila, "iva_uso_comun")),
                    neto_activo_fijo=_entero(col(fila, "neto_activo_fijo")),
                    iva_activo_fijo=_entero(col(fila, "iva_activo_fijo")),
                    iva_retenido=_entero(col(fila, "iva_retenido")),
                    otros_impuestos=otros,
                    tipo_doc_ref=int(ref_tipo) if ref_tipo and ref_tipo != "0" else None,
                    folio_ref=int(ref_folio) if ref_folio and ref_folio != "0" else None,
                    fila=n,
                )
            )
        except (ValueError, IndexError) as e:
            errores.append(f"fila {n}: {e}")
    return docs, errores


def totales(docs: list[Documento]) -> dict:
    """Totales por tipo de documento, para la cuadratura."""
    out: dict[int, dict] = {}
    for d in docs:
        t = out.setdefault(d.tipo_doc, {"cantidad": 0, "exento": 0, "neto": 0, "iva": 0, "total": 0})
        t["cantidad"] += 1
        t["exento"] += d.monto_exento
        t["neto"] += d.monto_neto
        t["iva"] += d.monto_iva
        t["total"] += d.monto_total
    return out
