"""Usuarios, sesión por cookie firmada y protección CSRF."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import HTTPException, Request

from . import config
from .datos import repo

COOKIE = "fijo_sesion"
ITERACIONES = 200_000


def _hash(clave: str, sal: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), ITERACIONES).hex()


def crear_usuario(usuario: str, nombre: str, clave: str, rol: str = "admin") -> None:
    sal = secrets.token_hex(16)
    repo().put("usuarios", usuario.lower(), {
        "usuario": usuario.lower(), "nombre": nombre, "rol": rol, "sal": sal, "hash": _hash(clave, sal), "activo": True,
    })


def verificar(usuario: str, clave: str) -> dict | None:
    u = repo().get("usuarios", (usuario or "").lower())
    if not u or not u.get("activo"):
        _hash(clave or "x", "00" * 16)  # mismo tiempo de respuesta exista o no el usuario
        return None
    return u if hmac.compare_digest(_hash(clave, u["sal"]), u["hash"]) else None


def _firma(texto: str) -> str:
    return hmac.new(config.SESSION_SECRET.encode(), texto.encode(), hashlib.sha256).hexdigest()


def emitir_cookie(usuario: str) -> str:
    carga = base64.urlsafe_b64encode(json.dumps(
        {"u": usuario, "exp": int(time.time()) + config.SESION_HORAS * 3600}).encode()).decode()
    return f"{carga}.{_firma(carga)}"


def leer_cookie(valor: str | None) -> str | None:
    if not valor or "." not in valor:
        return None
    carga, firma = valor.rsplit(".", 1)
    if not hmac.compare_digest(firma, _firma(carga)):
        return None
    datos = json.loads(base64.urlsafe_b64decode(carga))
    return datos["u"] if datos.get("exp", 0) > time.time() else None


def csrf_de(cookie: str) -> str:
    return _firma("csrf:" + cookie)[:32]


def publico(u: dict) -> dict:
    iniciales = "".join(p[0] for p in u["nombre"].split()[:2]).upper()
    return {"id": u["usuario"], "name": u["nombre"], "initials": iniciales,
            "role": "Administrador" if u.get("rol") == "admin" else "Usuario"}


def usuario_actual(request: Request) -> dict:
    """Dependencia: exige sesión; en métodos que modifican, exige además el token CSRF."""
    cookie = request.cookies.get(COOKIE)
    nombre = leer_cookie(cookie)
    u = repo().get("usuarios", nombre) if nombre else None
    if not u or not u.get("activo"):
        raise HTTPException(401, detail={"code": "UNAUTHORIZED", "message": "Tu sesión terminó. Vuelve a ingresar."})
    if request.method not in ("GET", "HEAD") and not hmac.compare_digest(
            request.headers.get("X-CSRF-Token", ""), csrf_de(cookie)):
        raise HTTPException(403, detail={"code": "CSRF", "message": "Solicitud no válida. Recarga la página."})
    return u
