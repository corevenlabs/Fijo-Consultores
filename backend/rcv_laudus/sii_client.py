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

from .rcv_parser import normalizar_csv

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
        self._preparar()

    def _preparar(self) -> None:
        """Abre la página del RCV como lo hace el navegador (deja las cookies de la app)."""
        token = self._token()
        # Si el SII dejó la cookie TOKEN solo para zeusr.sii.cl, la replicamos para www4.sii.cl.
        if token and not any(c.name == "TOKEN" and c.domain.endswith(".sii.cl") and c.domain.startswith(".") for c in self.cookies):
            self.cookies.set_cookie(http.cookiejar.Cookie(
                0, "TOKEN", token, None, False, ".sii.cl", True, True, "/", True, True, None, False, None, None, {}))
        try:
            with self.opener.open(urllib.request.Request(URL_REFERENCIA), timeout=60) as r:
                r.read()
        except urllib.error.URLError:
            pass  # no es crítico; la descarga dirá si falta algo

    def cookies_resumen(self) -> list[str]:
        """Nombres y dominios de las cookies (sin valores), para diagnóstico."""
        return sorted({f"{c.name}@{c.domain}" for c in self.cookies})

    def _token(self) -> str | None:
        for c in self.cookies:
            if c.name == "TOKEN":
                return c.value
        return None

    # -- llamadas a la página del RCV ----------------------------------
    def _facade(self, metodo: str, data: dict, reintentos: int | None = None) -> dict:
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
        total = reintentos or self.reintentos
        for intento in range(1, total + 1):
            req = urllib.request.Request(URL_FACADE + metodo, data=cuerpo, method="POST")
            req.add_header("Content-Type", "application/json")
            req.add_header("Accept", "application/json, text/plain, */*")
            req.add_header("Origin", "https://www4.sii.cl")
            req.add_header("Referer", URL_REFERENCIA)
            try:
                with self.opener.open(req, timeout=120) as r:
                    resp = json.loads(r.read().decode("utf-8", "replace"))
                estado = (resp.get("respEstado") or {}).get("codRespuesta")
                if estado not in (0, None):
                    msg = (resp.get("respEstado") or {}).get("msgeRespuesta", "")
                    raise ErrorSII(f"{metodo}: el SII respondió código {estado} {msg}")
                return resp
            except urllib.error.HTTPError as e:
                detalle = e.read().decode("utf-8", "replace")[:300].replace("\n", " ")
                ultimo = ErrorSII(f"HTTP {e.code}: {detalle}")
                if e.code < 502:  # error del pedido: reintentar no sirve
                    break
            except (urllib.error.URLError, ValueError) as e:
                ultimo = e
            except ErrorSII as e:
                ultimo = e
                break
            time.sleep(self.pausa * intento)
        raise ErrorSII(f"{metodo} falló: {ultimo}")

    def resumen(self, operacion: str, periodo: str) -> dict:
        """Resumen del RCV (lo primero que muestra la página): sirve para saber si hay registro."""
        return self._facade("getResumen", {
            "rutEmisor": self.num, "dvEmisor": self.dv, "ptributario": periodo,
            "estadoContab": "REGISTRO", "operacion": operacion, "busquedaInicial": True,
        }, reintentos=1)

    CODIGO_SIN_DATOS = 99  # "no hay documentos o debe ser de forma diferida"
    # Códigos con que el resumen del SII dice "no hay registros en el mes"
    # (3 confirmado con una empresa sin compras en 2026-11).
    CODIGOS_RESUMEN_VACIO = (3, 99)

    @staticmethod
    def _tipos_con_documentos(resumen: dict) -> dict[int, int]:
        """{tipo de documento: cantidad} según el resumen del mes (nombres de campo tolerantes)."""
        out: dict[int, int] = {}
        for fila in resumen.get("data") or []:
            tipo = next((fila[k] for k in fila if "tipodoc" in k.lower() and isinstance(fila[k], int)), None)
            cant = next((fila[k] for k in fila if "totdoc" in k.lower() and isinstance(fila[k], (int, float))), None)
            if tipo is not None and cant:
                out[int(tipo)] = int(cant)
        return out

    def _exportar(self, metodo: str, operacion: str, periodo: str, cod_tipo: int) -> str:
        resp = self._facade(metodo, {
            "rutEmisor": self.num,
            "dvEmisor": self.dv,
            "ptributario": periodo,
            "codTipoDoc": cod_tipo,
            "operacion": "",
            "estadoContab": "REGISTRO",
        })
        lineas = resp.get("data") or []
        texto = lineas if isinstance(lineas, str) else "\n".join(lineas)
        return normalizar_csv(texto, operacion)

    def descargar_detalle(self, operacion: str, periodo: str) -> str:
        """Devuelve el CSV del detalle del Registro (operacion: COMPRA o VENTA; periodo: AAAAMM).

        Un mes sin movimientos devuelve "" (no es error). Si el SII pide descarga
        "diferida" por volumen, se baja por tipo de documento y se junta en un solo CSV.
        """
        metodo = "getDetalleCompraExport" if operacion == "COMPRA" else "getDetalleVentaExport"
        try:
            return self._exportar(metodo, operacion, periodo, 0)
        except ErrorSII as e:
            if f"código {self.CODIGO_SIN_DATOS}" not in str(e):
                raise
        # Código 99: o no hay documentos, o son demasiados para una sola descarga.
        try:
            tipos = self._tipos_con_documentos(self.resumen(operacion, periodo))
        except ErrorSII as e:
            if any(f"código {c} " in f"{e} " for c in self.CODIGOS_RESUMEN_VACIO):
                return ""  # el resumen tampoco tiene datos: mes sin movimientos
            raise
        if not tipos:
            return ""
        encabezado, filas = None, []
        for tipo in sorted(tipos):
            try:
                texto = self._exportar(metodo, operacion, periodo, tipo)
            except ErrorSII as e:
                raise ErrorSII(
                    f"{operacion} {periodo}: el SII exige descarga diferida para el tipo {tipo} "
                    f"({tipos[tipo]} documentos). Hay que pedirla en el SII o subir el CSV a mano. Detalle: {e}"
                ) from e
            lineas = [l for l in texto.splitlines() if l.strip()]
            if lineas:
                encabezado = encabezado or lineas[0]
                filas.extend(lineas[1:])
        return "\n".join([encabezado, *filas]) if encabezado else ""


def descargar_rcv(rut: str, clave: str, periodo: str) -> dict[str, str]:
    """Inicia sesión y baja compras y ventas del período. Devuelve {'COMPRA': csv, 'VENTA': csv}."""
    s = SesionSII(rut)
    s.iniciar(clave)
    return {op: s.descargar_detalle(op, periodo) for op in ("COMPRA", "VENTA")}
