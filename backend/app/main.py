"""API del dashboard (contrato de docs/INTEGRATION.md) y archivos del frontend.

Todo bajo un mismo dominio (la URL *.run.app de Cloud Run): /api/... es la API y el resto es el build de React.
"""
from __future__ import annotations

import hmac

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, servicio as s
from .seguridad import COOKIE, csrf_de, emitir_cookie, leer_cookie, publico, usuario_actual, verificar
from .trabajos import lanzar
from .datos import repo

app = FastAPI(title="Fijo Consultores · RCV → Laudus", docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(HTTPException)
async def _http(_, exc: HTTPException):
    d = exc.detail if isinstance(exc.detail, dict) else {"code": "HTTP_ERROR", "message": str(exc.detail)}
    return JSONResponse(d, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def _val(_, exc: RequestValidationError):
    return JSONResponse({"code": "VALIDATION", "message": "Revisa los datos enviados.", "errors": exc.errors()}, 422)


@app.middleware("http")
async def _cabeceras(request: Request, call_next):
    r = await call_next(request)
    r.headers.setdefault("X-Content-Type-Options", "nosniff")
    r.headers.setdefault("Referrer-Policy", "same-origin")
    r.headers.setdefault("X-Frame-Options", "DENY")
    if request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r


# ---------------------------------------------------------------- sesión
@app.get("/api/auth/session")
def sesion(request: Request):
    cookie = request.cookies.get(COOKIE)
    nombre = leer_cookie(cookie)
    u = repo().get("usuarios", nombre) if nombre else None
    if not u or not u.get("activo"):
        raise HTTPException(401, detail={"code": "UNAUTHORIZED", "message": "Sin sesión."})
    return {"user": publico(u), "csrfToken": csrf_de(cookie)}


@app.post("/api/auth/login")
def login(datos: dict, response: Response):
    u = verificar(datos.get("username", ""), datos.get("password", ""))
    if not u:
        raise HTTPException(401, detail={"code": "INVALID_CREDENTIALS", "message": "Usuario o contraseña incorrectos."})
    cookie = emitir_cookie(u["usuario"])
    response.set_cookie(COOKIE, cookie, httponly=True, secure=config.COOKIE_SEGURA, samesite="strict",
                        max_age=config.SESION_HORAS * 3600, path="/")
    s.bitacora(u["usuario"], "ingreso", {})
    return {"user": publico(u), "csrfToken": csrf_de(cookie)}


@app.post("/api/auth/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")


# ---------------------------------------------------------------- panel
@app.get("/api/dashboard")
def dashboard(period: str, u=Depends(usuario_actual)):
    return s.snapshot(period)


@app.get("/api/clients")
def clientes(active: bool | None = None, search: str = "", u=Depends(usuario_actual)):
    items = [c for c in s.clientes() if (active is None or c["active"] == active)
             and search.lower() in (c["name"] + c["rut"]).lower()]
    return {"items": items, "total": len(items), "page": 1, "pageSize": len(items)}


@app.post("/api/clients", status_code=201)
def crear_cliente(datos: dict, u=Depends(usuario_actual)):
    return s.crear_cliente(datos, u["usuario"])


@app.patch("/api/clients/{id_}")
def actualizar_cliente(id_: str, datos: dict, u=Depends(usuario_actual)):
    return s.actualizar_cliente(id_, datos, u["usuario"])


@app.get("/api/settings")
def ajustes(u=Depends(usuario_actual)):
    return s.ajustes()


@app.patch("/api/settings")
def guardar_ajustes(datos: dict, u=Depends(usuario_actual)):
    return s.guardar_ajustes(datos, u["usuario"])


@app.put("/api/settings/laudus")
def laudus(datos: dict, u=Depends(usuario_actual)):
    s.configurar_laudus(datos.get("user", ""), datos.get("password", ""), u["usuario"])
    return s.ajustes()


# ---------------------------------------------------------------- cargas
@app.post("/api/loads/preview")
def preview(datos: dict, u=Depends(usuario_actual)):
    return s.previsualizar(datos.get("clientIds") or [], datos.get("period", ""))


def _crear_y_lanzar(ids, periodo, usuario, idem, accion="cargar", subidos=None, origen="manual"):
    carga = s.crear_carga(ids, periodo, usuario, idem, accion, subidos, origen)
    if carga["status"] == "queued" and carga.get("_lanzada") is None:
        carga["_lanzada"] = True
        repo().put("cargas", carga["id"], carga)
        lanzar(carga["id"])
    return {"id": carga["id"], "status": carga["status"]}


@app.post("/api/loads", status_code=202)
def crear_carga(datos: dict, idempotency_key: str = Header(..., alias="Idempotency-Key"), u=Depends(usuario_actual)):
    accion = "simular" if datos.get("simulate") else "cargar"
    return _crear_y_lanzar(datos.get("clientIds") or [], datos.get("period", ""), u["usuario"], idempotency_key, accion)


@app.post("/api/loads/revert", status_code=202)
def revertir(datos: dict, idempotency_key: str = Header(..., alias="Idempotency-Key"), u=Depends(usuario_actual)):
    return _crear_y_lanzar([datos.get("clientId")], datos.get("period", ""), u["usuario"], idempotency_key, "revertir")


@app.post("/api/clients/{id_}/rcv", status_code=202)
async def subir_rcv(id_: str, period: str = Form(...), compras: UploadFile | None = File(None),
                    ventas: UploadFile | None = File(None), u=Depends(usuario_actual)):
    leer = lambda f: f.file.read().decode("utf-8-sig", "replace") if f else None  # noqa: E731
    rutas = s.guardar_archivos(id_, period, leer(compras), leer(ventas))
    return _crear_y_lanzar([id_], period, u["usuario"], None, "cargar", rutas, "archivo")


@app.get("/api/loads/{id_}")
def carga(id_: str, u=Depends(usuario_actual)):
    c = s.obtener_carga(id_)
    return {k: v for k, v in c.items() if k not in ("files", "_lanzada")}


@app.get("/api/loads/{id_}/documents")
def documentos(id_: str, page: int = 1, u=Depends(usuario_actual)):
    docs = s.documentos_carga(id_)
    por = 200
    return {"items": docs[(page - 1) * por: page * por], "total": len(docs), "page": page, "pageSize": por}


@app.get("/api/history")
def historial(period: str, page: int = 1, u=Depends(usuario_actual)):
    items = s.historial(period)
    return {"items": items[(page - 1) * 50: page * 50], "total": len(items), "page": page, "pageSize": 50}


# ---------------------------------------------------------------- programación
@app.get("/api/schedules")
def programaciones(u=Depends(usuario_actual)):
    return {"items": repo().list("programaciones")}


@app.post("/api/schedules", status_code=201)
def crear_programacion(datos: dict, u=Depends(usuario_actual)):
    return s.crear_programacion(datos, u["usuario"])


@app.patch("/api/schedules/{id_}")
def pausar(id_: str, datos: dict, u=Depends(usuario_actual)):
    return s.pausar_programacion(id_, datos.get("enabled", True), u["usuario"])


@app.post("/api/internal/tick")
def tick(x_tick_token: str = Header("", alias="X-Tick-Token")):
    """Cloud Scheduler, cada hora: carga del día 1, segunda pasada y programaciones vencidas."""
    if not config.TICK_TOKEN or not hmac.compare_digest(x_tick_token, config.TICK_TOKEN):
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "No autorizado."})
    ids = s.tick()
    for id_ in ids:
        c = repo().get("cargas", id_)
        if c and c["status"] == "queued" and not c.get("_lanzada"):
            c["_lanzada"] = True
            repo().put("cargas", id_, c)
            lanzar(id_)
    return {"launched": ids}


@app.get("/api/health")
def salud():
    return {"ok": True, "mode": config.MODO}


# ---------------------------------------------------------------- frontend
if config.FRONT_BUILD.exists():
    app.mount("/static", StaticFiles(directory=config.FRONT_BUILD / "static"), name="static")

    @app.get("/{ruta:path}", include_in_schema=False)
    def front(ruta: str):
        if ruta.startswith("api/"):
            raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "No existe."})
        archivo = (config.FRONT_BUILD / ruta).resolve()
        if ruta and archivo.is_file() and config.FRONT_BUILD.resolve() in archivo.parents:
            return FileResponse(archivo)
        return FileResponse(config.FRONT_BUILD / "index.html")
