"""Descarga del detalle del RCV desde el SII.

Hace lo mismo que el proceso actual de Fijo: inicia sesión con RUT y clave,
entra al Registro de Compras y Ventas y baja el detalle del Registro de compras
y de ventas de un período.

Opción A (esta): las mismas llamadas que hace la página del RCV
(www4.sii.cl/consdcvinternetui). Es rápida y no necesita navegador.
⚠ Las direcciones y el formato de las llamadas NO son públicos: se deben
confirmar en la primera prueba con la cuenta de Orlando (ver PLAN_PILOTO.md).
Si el SII lo impide, la opción B es Playwright.

La clave nunca se guarda ni se imprime.
"""
from __future__ import annotations

import http.cookiejar
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

URL_LOGIN = "https://zeusr.sii.cl/cgi_AUT2000/CAutInicio.cgi"
URL_REFERENCIA = "https://www4.sii.cl/consdcvinternetui/"
URL_FACADE = "https://www4.sii.cl/consdcvinternetui/services/data/facadeService/"
NAMESPACE = "cl.sii.sdi.lob.diii.consdcv.data.api.interfaces.FacadeService/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


class ErrorSII(Exception):
    """Falla del SII (caído, respuesta inesperada)."""


class ClaveInvalida(ErrorSII):
    """El SII rechazó el RUT o la clave (o la clave está bloqueada)."""


def _separar_rut(rut: str) -> tuple[str, str]:
    r = rut.replace(".", "").upper().strip()
    num, dv = r.split("-") if "-" in r else (r[:-1], r[-1])
    return num, dv


class SesionSII:
    def __init__(self, rut: str, reintentos: int = 3, pausa: float = 5.0):
        self.rut = rut
        self.num, self.dv = _separar_rut(rut)
        self.reintentos = reintentos
        self.pausa = pausa
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))
        self.opener.addheaders = [("User-Agent", UA)]

    # -- sesión ---------------------------------------------------------
    def iniciar(self, clave: str) -> None:
        datos = urllib.parse.urlencode(
            {
                "rut": self.num,
                "dv": self.dv,
                "referencia": URL_REFERENCIA,
                "411": "",
                "rutcntr": f"{self.num}-{self.dv}",
                "clave": clave,
            }
        ).encode()
        req = urllib.request.Request(URL_LOGIN, data=datos, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        try:
            with self.opener.open(req, timeout=60) as r:
                html = r.read().decode("latin-1", "replace")
        except urllib.error.URLError as e:
            raise ErrorSII(f"no se pudo conectar al SII: {e}") from e
        if not self._token():
            if "clave" in html.lower() and ("incorrect" in html.lower() or "bloque" in html.lower()):
                raise ClaveInvalida(f"el SII rechazó la clave de {self.rut}")
            raise ClaveInvalida(f"el SII no entregó sesión para {self.rut} (clave inválida o bloqueada)")

    def _token(self) -> str | None:
        for c in self.cookies:
            if c.name == "TOKEN":
                return c.value
        return None

    # -- llamadas a la página del RCV ----------------------------------
    def _facade(self, metodo: str, data: dict) -> dict:
        cuerpo = json.dumps(
            {
                "metaData": {
                    "namespace": NAMESPACE + metodo,
                    "conversationId": self._token(),
                    "transactionId": str(uuid.uuid4()),
                    "page": None,
                },
                "data": data,
            }
        ).encode()
        ultimo: Exception | None = None
        for intento in range(1, self.reintentos + 1):
            req = urllib.request.Request(URL_FACADE + metodo, data=cuerpo, method="POST")
            req.add_header("Content-Type", "application/json")
            req.add_header("Accept", "application/json")
            try:
                with self.opener.open(req, timeout=120) as r:
                    resp = json.loads(r.read().decode("utf-8", "replace"))
                estado = (resp.get("respEstado") or {}).get("codRespuesta")
                if estado not in (0, None):
                    msg = (resp.get("respEstado") or {}).get("msgeRespuesta", "")
                    raise ErrorSII(f"{metodo}: el SII respondió código {estado} {msg}")
                return resp
            except (urllib.error.URLError, ValueError, ErrorSII) as e:
                ultimo = e
                time.sleep(self.pausa * intento)
        raise ErrorSII(f"{metodo} falló después de {self.reintentos} intentos: {ultimo}")

    def descargar_detalle(self, operacion: str, periodo: str) -> str:
        """Devuelve el CSV del detalle del Registro (operacion: COMPRA o VENTA; periodo: AAAAMM)."""
        metodo = "getDetalleCompraExport" if operacion == "COMPRA" else "getDetalleVentaExport"
        resp = self._facade(
            metodo,
            {
                "rutEmisor": self.num,
                "dvEmisor": self.dv,
                "ptributario": periodo,
                "codTipoDoc": 0,
                "operacion": operacion,
                "estadoContab": "REGISTRO",
            },
        )
        lineas = resp.get("data") or []
        if isinstance(lineas, str):
            return lineas
        return "\n".join(lineas)


def descargar_rcv(rut: str, clave: str, periodo: str) -> dict[str, str]:
    """Inicia sesión y baja compras y ventas del período. Devuelve {'COMPRA': csv, 'VENTA': csv}."""
    s = SesionSII(rut)
    s.iniciar(clave)
    return {op: s.descargar_detalle(op, periodo) for op in ("COMPRA", "VENTA")}
