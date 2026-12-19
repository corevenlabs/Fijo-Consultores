"""Persistencia: documentos (Firestore o JSON local), secretos y archivos."""
from __future__ import annotations

import json
import re
import threading
from datetime import date
from pathlib import Path

from . import config


# ---------------------------------------------------------------- documentos
class RepoLocal:
    """Colecciones en un archivo JSON (solo desarrollo)."""

    def __init__(self, carpeta: Path):
        carpeta.mkdir(parents=True, exist_ok=True)
        self.ruta = carpeta / "datos.json"
        self._lock = threading.RLock()

    def _todo(self) -> dict:
        return json.loads(self.ruta.read_text(encoding="utf-8")) if self.ruta.exists() else {}

    def _guardar(self, d: dict) -> None:
        tmp = self.ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        tmp.replace(self.ruta)

    def get(self, col: str, id_: str) -> dict | None:
        with self._lock:
            return self._todo().get(col, {}).get(id_)

    def put(self, col: str, id_: str, datos: dict, merge: bool = False) -> None:
        with self._lock:
            d = self._todo()
            c = d.setdefault(col, {})
            c[id_] = {**c.get(id_, {}), **datos} if merge else datos
            self._guardar(d)

    def delete(self, col: str, id_: str) -> None:
        with self._lock:
            d = self._todo()
            d.get(col, {}).pop(id_, None)
            self._guardar(d)

    def list(self, col: str, **iguales) -> list[dict]:
        with self._lock:
            filas = list(self._todo().get(col, {}).values())
        return [f for f in filas if all(f.get(k) == v for k, v in iguales.items())]

    def incr(self, col: str, id_: str, campo: str, n: int) -> None:
        with self._lock:
            d = self._todo()
            c = d.setdefault(col, {})
            fila = c.setdefault(id_, {})
            fila[campo] = fila.get(campo, 0) + n
            self._guardar(d)


class RepoFirestore:
    def __init__(self):
        from google.cloud import firestore  # import diferido: no se necesita en local

        self._fs = firestore
        self.db = firestore.Client(project=config.PROYECTO or None)

    def get(self, col, id_):
        s = self.db.collection(col).document(id_).get()
        return s.to_dict() if s.exists else None

    def put(self, col, id_, datos, merge=False):
        self.db.collection(col).document(id_).set(datos, merge=merge)

    def delete(self, col, id_):
        self.db.collection(col).document(id_).delete()

    def list(self, col, **iguales):
        q = self.db.collection(col)
        for k, v in iguales.items():
            q = q.where(filter=self._fs.FieldFilter(k, "==", v))
        return [s.to_dict() for s in q.stream()]

    def incr(self, col, id_, campo, n):
        self.db.collection(col).document(id_).set({campo: self._fs.Increment(n)}, merge=True)


# ---------------------------------------------------------------- secretos
def _id_secreto(nombre: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "-", nombre)


class SecretosLocal:
    """⚠ Solo desarrollo: guarda en texto en backend/estado/secretos-dev.json (ignorado por git)."""

    def __init__(self, carpeta: Path):
        self.ruta = carpeta / "secretos-dev.json"

    def _todo(self):
        return json.loads(self.ruta.read_text(encoding="utf-8")) if self.ruta.exists() else {}

    def put(self, nombre, valor):
        d = self._todo(); d[_id_secreto(nombre)] = valor
        self.ruta.write_text(json.dumps(d), encoding="utf-8")

    def get(self, nombre):
        return self._todo().get(_id_secreto(nombre))

    def delete(self, nombre):
        d = self._todo(); d.pop(_id_secreto(nombre), None)
        self.ruta.write_text(json.dumps(d), encoding="utf-8")


class SecretosGCP:
    """Secret Manager del proyecto de Fijo. Una versión nueva por cada cambio; se destruyen las anteriores."""

    def __init__(self):
        from google.cloud import secretmanager

        self.c = secretmanager.SecretManagerServiceClient()
        self.padre = f"projects/{config.PROYECTO}"

    def _ruta(self, nombre):
        return f"{self.padre}/secrets/{_id_secreto(nombre)}"

    def put(self, nombre, valor):
        from google.api_core.exceptions import AlreadyExists

        try:
            self.c.create_secret(request={"parent": self.padre, "secret_id": _id_secreto(nombre),
                                          "secret": {"replication": {"automatic": {}}}})
        except AlreadyExists:
            pass
        nueva = self.c.add_secret_version(request={"parent": self._ruta(nombre),
                                                   "payload": {"data": valor.encode()}})
        for v in self.c.list_secret_versions(request={"parent": self._ruta(nombre)}):
            if v.name != nueva.name and v.state.name == "ENABLED":
                self.c.destroy_secret_version(request={"name": v.name})

    def get(self, nombre):
        from google.api_core.exceptions import NotFound

        try:
            r = self.c.access_secret_version(request={"name": self._ruta(nombre) + "/versions/latest"})
            return r.payload.data.decode()
        except NotFound:
            return None

    def delete(self, nombre):
        from google.api_core.exceptions import NotFound

        try:
            self.c.delete_secret(request={"name": self._ruta(nombre)})
        except NotFound:
            pass


# ---------------------------------------------------------------- archivos
class ArchivosLocal:
    def __init__(self, carpeta: Path):
        self.raiz = carpeta / "archivos"

    def put(self, ruta: str, texto: str):
        p = self.raiz / ruta
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")

    def get(self, ruta: str) -> str | None:
        p = self.raiz / ruta
        return p.read_text(encoding="utf-8") if p.exists() else None

    def listar(self, prefijo: str) -> list[str]:
        base = self.raiz / prefijo
        return sorted(str(p.relative_to(self.raiz)).replace("\\", "/") for p in base.parent.glob(base.name + "*")) if base.parent.exists() else []


class ArchivosGCS:
    def __init__(self):
        from google.cloud import storage

        self.b = storage.Client(project=config.PROYECTO or None).bucket(config.BUCKET)

    def put(self, ruta, texto):
        self.b.blob(ruta).upload_from_string(texto, content_type="text/csv; charset=utf-8")

    def get(self, ruta):
        blob = self.b.blob(ruta)
        return blob.download_as_text() if blob.exists() else None

    def listar(self, prefijo):
        return sorted(b.name for b in self.b.list_blobs(prefix=prefijo))


# ---------------------------------------------------------------- instancias
_cache: dict = {}


def repo():
    if "repo" not in _cache:
        _cache["repo"] = RepoFirestore() if config.MODO == "gcp" else RepoLocal(config.CARPETA_LOCAL)
    return _cache["repo"]


def secretos():
    if "sec" not in _cache:
        _cache["sec"] = SecretosGCP() if config.MODO == "gcp" else SecretosLocal(config.CARPETA_LOCAL)
    return _cache["sec"]


def archivos():
    if "arc" not in _cache:
        _cache["arc"] = ArchivosGCS() if config.MODO == "gcp" else ArchivosLocal(config.CARPETA_LOCAL)
    return _cache["arc"]


# ---------------------------------------------------------------- almacén para la corrida
class AlmacenRepo:
    """Misma interfaz que rcv_laudus.almacen.AlmacenLocal, sobre repo() y archivos()."""

    def __init__(self):
        self.r, self.a = repo(), archivos()

    def cargados(self, cliente):
        return {f["llave"]: f for f in self.r.list("documentos", cliente=cliente)}

    def registrar_cargado(self, cliente, llave, info):
        self.r.put("documentos", f"{cliente}|{llave}", {**info, "cliente": cliente, "llave": llave})

    def quitar_cargado(self, cliente, llave):
        self.r.delete("documentos", f"{cliente}|{llave}")

    def sumar_llamadas(self, vatid, n=1):
        self.r.incr("cuota", f"{vatid}|{date.today():%Y%m}", "llamadas", n)

    def llamadas_mes(self, vatid):
        return (self.r.get("cuota", f"{vatid}|{date.today():%Y%m}") or {}).get("llamadas", 0)

    def guardar_csv(self, cliente, periodo, operacion, texto):
        from datetime import datetime

        ruta = f"rcv/{cliente}/{periodo}_{operacion}_{datetime.now():%Y%m%d-%H%M%S}.csv"
        self.a.put(ruta, texto)
        return ruta

    def guardar_corrida(self, corrida):
        self.r.put("corridas", corrida["id"], corrida)

    def corridas(self, cliente=None):
        return self.r.list("corridas", **({"cliente": cliente} if cliente else {}))
