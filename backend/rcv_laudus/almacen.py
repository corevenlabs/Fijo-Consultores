"""Registro de la corrida.

En local: archivos JSON en ./estado (no se suben al repositorio).
En Google Cloud: la misma interfaz sobre Firestore y Cloud Storage (pendiente).

Guarda:
- los documentos creados por el sistema, con su id en Laudus (se usa para la reversa);
- las llamadas a Laudus por RUT y mes (cuota de 2.000);
- las corridas, con su resultado y sus alertas;
- los CSV originales.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path


class AlmacenLocal:
    def __init__(self, carpeta: str | Path):
        self.raiz = Path(carpeta)
        self.raiz.mkdir(parents=True, exist_ok=True)

    # -- utilidades -------------------------------------------------------
    def _leer(self, ruta: Path, defecto):
        if ruta.exists():
            return json.loads(ruta.read_text(encoding="utf-8"))
        return defecto

    def _escribir(self, ruta: Path, datos) -> None:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        tmp.replace(ruta)

    def _dir(self, cliente: str) -> Path:
        return self.raiz / "clientes" / cliente.replace(".", "")

    # -- documentos cargados -----------------------------------------------
    def cargados(self, cliente: str) -> dict[str, dict]:
        """llave -> {laudus_id, operacion, periodo, corrida, fecha}"""
        return self._leer(self._dir(cliente) / "cargados.json", {})

    def registrar_cargado(self, cliente: str, llave: str, info: dict) -> None:
        ruta = self._dir(cliente) / "cargados.json"
        datos = self._leer(ruta, {})
        datos[llave] = info
        self._escribir(ruta, datos)

    def quitar_cargado(self, cliente: str, llave: str) -> None:
        ruta = self._dir(cliente) / "cargados.json"
        datos = self._leer(ruta, {})
        datos.pop(llave, None)
        self._escribir(ruta, datos)

    # -- cuota ------------------------------------------------------------
    def sumar_llamadas(self, vatid: str, n: int = 1) -> None:
        mes = date.today().strftime("%Y%m")
        ruta = self.raiz / "cuota.json"
        datos = self._leer(ruta, {})
        clave = f"{vatid}|{mes}"
        datos[clave] = datos.get(clave, 0) + n
        self._escribir(ruta, datos)

    def llamadas_mes(self, vatid: str) -> int:
        mes = date.today().strftime("%Y%m")
        return self._leer(self.raiz / "cuota.json", {}).get(f"{vatid}|{mes}", 0)

    # -- archivos y corridas -------------------------------------------------
    def guardar_csv(self, cliente: str, periodo: str, operacion: str, texto: str) -> Path:
        sello = datetime.now().strftime("%Y%m%d-%H%M%S")
        ruta = self._dir(cliente) / "rcv" / f"{periodo}_{operacion}_{sello}.csv"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
        return ruta

    def ultimo_csv(self, cliente: str, periodo: str, operacion: str) -> str | None:
        archivos = sorted((self._dir(cliente) / "rcv").glob(f"{periodo}_{operacion}_*.csv"))
        return archivos[-1].read_text(encoding="utf-8") if archivos else None

    def guardar_corrida(self, corrida: dict) -> Path:
        ruta = self.raiz / "corridas" / f"{corrida['id']}.json"
        self._escribir(ruta, corrida)
        return ruta

    def corridas(self, cliente: str | None = None) -> list[dict]:
        out = [self._leer(p, {}) for p in sorted((self.raiz / "corridas").glob("*.json"))]
        return [c for c in out if cliente is None or c.get("cliente") == cliente]
