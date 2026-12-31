"""Reglas del negocio entre la API y el motor rcv_laudus."""
from __future__ import annotations

import json
import re
import smtplib
import uuid
from datetime import datetime, timedelta
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from rcv_laudus.corrida import Corrida, revertir
from rcv_laudus.modelos import Cliente

from . import config
from .datos import AlmacenRepo, archivos, repo, secretos

ZONA = ZoneInfo(config.ZONA)
COLORES = ["purple", "orange", "blue", "pink", "mint"]
ESTADO_REGISTRO = {"ok": "completed", "simulado": "pending", "con_observaciones": "review",
                   "cuota": "review", "error": "review", "mes_bloqueado": "blocked"}
MENSAJES = {"completed": "Carga completada", "review": "Necesita revisión", "blocked": "Mes bloqueado",
            "pending": "Simulación"}


def error(status: int, code: str, message: str):
    return HTTPException(status, detail={"code": code, "message": message})


def ahora() -> datetime:
    return datetime.now(ZONA)


# ---------------------------------------------------------------- utilidades
def rut_id(rut: str) -> str:
    return re.sub(r"[^0-9K]", "", (rut or "").upper())


def rut_valido(rut: str) -> bool:
    c = rut_id(rut)
    if not re.fullmatch(r"\d{7,8}[0-9K]", c):
        return False
    suma, f = 0, 2
    for d in reversed(c[:-1]):
        suma += int(d) * f
        f = 2 if f == 7 else f + 1
    r = 11 - suma % 11
    return c[-1] == ("0" if r == 11 else "K" if r == 10 else str(r))


def rut_guion(rut: str) -> str:
    c = rut_id(rut)
    return f"{c[:-1]}-{c[-1]}"


def rut_formato(rut: str) -> str:
    c = rut_id(rut)
    cuerpo = f"{int(c[:-1]):,}".replace(",", ".")
    return f"{cuerpo}-{c[-1]}"


def periodo_sii(p: str) -> str:          # "2026-11" -> "202611"
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", p or ""):
        raise error(422, "PERIOD", "El período debe tener formato AAAA-MM.")
    return p.replace("-", "")


def periodo_anterior(fecha: datetime) -> str:
    primero = fecha.replace(day=1)
    return (primero - timedelta(days=1)).strftime("%Y-%m")


def _tipos() -> dict[str, int]:
    datos = json.loads(config.TIPOS_DOCUMENTO.read_text(encoding="utf-8"))
    return {k: v for k, v in datos.items() if not k.startswith("_") and v}


def _laudus_cred() -> tuple[str, str]:
    raw = secretos().get("laudus")
    if not raw:
        raise error(422, "LAUDUS_NOT_CONFIGURED", "Falta configurar la cuenta de Laudus.")
    d = json.loads(raw)
    return d["user"], d["password"]


def verificar_acceso(rut: str, clave_sii: str | None, laudus_vatid: str | None) -> list[str]:
    """Prueba la clave del SII y el acceso de la cuenta de Laudus a la empresa antes de guardar.

    Un rechazo claro (clave mala, sin acceso) corta con 422. Si el SII o Laudus no responden
    se guarda igual y se devuelve un aviso, para no bloquear a Fijo por una caída ajena.
    """
    from rcv_laudus.laudus_client import ErrorLaudus, SesionLaudus
    from rcv_laudus.sii_client import ClaveInvalida, ErrorSII, SesionSII
    avisos: list[str] = []
    if clave_sii:
        try:
            SesionSII(rut_guion(rut), reintentos=1).iniciar(clave_sii)
        except ClaveInvalida:
            raise error(422, "SII_PASSWORD", "El SII rechazó la clave de este RUT. Revísala antes de volver a "
                                             "intentar: varios intentos fallidos bloquean la clave en el SII.")
        except (ErrorSII, OSError) as e:
            avisos.append(f"No se pudo comprobar la clave en el SII ahora ({e}). Se guardó igual.")
    if laudus_vatid:
        if not secretos().get("laudus"):
            avisos.append("Falta configurar la cuenta de Laudus en Ajustes.")
        else:
            usuario_l, clave_l = _laudus_cred()
            try:
                SesionLaudus(usuario_l, clave_l, rut_guion(laudus_vatid)).login()
            except ErrorLaudus as e:
                if e.estado in (400, 401, 403, 404, 422):
                    raise error(422, "LAUDUS_ACCESS", f"La cuenta de Laudus ({usuario_l}) no pudo entrar a la empresa "
                                                      f"{rut_formato(laudus_vatid)}. Revisa el RUT en Laudus o la cuenta en Ajustes.")
                avisos.append(f"No se pudo comprobar Laudus ahora ({e}). Se guardó igual.")
            except OSError as e:
                avisos.append(f"No se pudo comprobar Laudus ahora ({e}). Se guardó igual.")
    return avisos


def bitacora(usuario: str, accion: str, detalle: dict) -> None:
    id_ = f"{ahora():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}"
    repo().put("bitacora", id_, {"id": id_, "fecha": ahora().isoformat(), "usuario": usuario,
                                 "accion": accion, "detalle": detalle})


# ---------------------------------------------------------------- clientes
def _cliente_publico(c: dict) -> dict:
    return {k: c[k] for k in ("id", "name", "rut", "initials", "color", "active", "laudusVatId")} | {
        "siiConfigured": bool(c.get("siiConfigured"))}


def clientes() -> list[dict]:
    return sorted((_cliente_publico(c) for c in repo().list("clientes")), key=lambda c: c["name"].lower())


def crear_cliente(datos: dict, usuario: str) -> dict:
    name = (datos.get("name") or "").strip()
    rut = datos.get("rut") or ""
    if len(name) < 3:
        raise error(422, "VALIDATION", "Escribe un nombre de al menos 3 caracteres.")
    if not rut_valido(rut):
        raise error(422, "VALIDATION", "Revisa el RUT y su dígito verificador.")
    id_ = rut_id(rut)
    if repo().get("clientes", id_):
        raise error(409, "DUPLICATE_RUT", "Ya existe un cliente con ese RUT.")
    laudus = datos.get("laudusVatId") or rut
    if not rut_valido(laudus):
        raise error(422, "VALIDATION", "Revisa el RUT de la empresa en Laudus.")
    avisos = verificar_acceso(rut, datos.get("siiPassword"), laudus)
    c = {"id": id_, "name": name, "rut": rut_formato(rut),
         "initials": "".join(w[0] for w in name.split()[:2]).upper(),
         "color": COLORES[len(repo().list("clientes")) % len(COLORES)], "active": True,
         "laudusVatId": rut_guion(laudus), "siiConfigured": False, "createdAt": ahora().isoformat()}
    if datos.get("siiPassword"):
        secretos().put(f"sii-{id_}", datos["siiPassword"])
        c["siiConfigured"] = True
    repo().put("clientes", id_, c)
    bitacora(usuario, "cliente_creado", {"cliente": id_})
    return _cliente_publico(c) | {"warnings": avisos}


def actualizar_cliente(id_: str, datos: dict, usuario: str) -> dict:
    c = repo().get("clientes", id_)
    if not c:
        raise error(404, "NOT_FOUND", "Cliente no encontrado.")
    if "name" in datos and len((datos["name"] or "").strip()) >= 3:
        c["name"] = datos["name"].strip()
    if datos.get("laudusVatId") and not rut_valido(datos["laudusVatId"]):
        raise error(422, "VALIDATION", "Revisa el RUT de la empresa en Laudus.")
    avisos = verificar_acceso(c["rut"], datos.get("siiPassword"), datos.get("laudusVatId"))
    if datos.get("laudusVatId"):
        c["laudusVatId"] = rut_guion(datos["laudusVatId"])
    if datos.get("siiPassword"):
        secretos().put(f"sii-{id_}", datos["siiPassword"])
        c["siiConfigured"] = True
        bitacora(usuario, "clave_sii_actualizada", {"cliente": id_})
    if "active" in datos:
        c["active"] = bool(datos["active"])
        if not c["active"]:  # el acuerdo: al desactivar se eliminan sus credenciales del SII
            secretos().delete(f"sii-{id_}")
            c["siiConfigured"] = False
        bitacora(usuario, "cliente_activado" if c["active"] else "cliente_desactivado", {"cliente": id_})
    repo().put("clientes", id_, c)
    return _cliente_publico(c) | {"warnings": avisos}


def configurar_laudus(user: str, password: str, usuario: str) -> None:
    if not user or not password:
        raise error(422, "VALIDATION", "Ingresa usuario y contraseña de Laudus.")
    secretos().put("laudus", json.dumps({"user": user, "password": password}))
    repo().put("ajustes", "laudus", {"configurado": True, "usuario": user, "fecha": ahora().isoformat()})
    bitacora(usuario, "laudus_configurado", {"usuario": user})


def ajustes() -> dict:
    a = repo().get("ajustes", "general") or {}
    return {"laudusConfigured": bool((repo().get("ajustes", "laudus") or {}).get("configurado")),
            "laudusUser": (repo().get("ajustes", "laudus") or {}).get("usuario", ""),
            "alertEmails": a.get("alertEmails", []), "secondPassDay": a.get("secondPassDay", 10)}


def guardar_ajustes(datos: dict, usuario: str) -> dict:
    a = repo().get("ajustes", "general") or {}
    if "alertEmails" in datos:
        a["alertEmails"] = [e.strip() for e in datos["alertEmails"] if "@" in e][:20]
    if "secondPassDay" in datos:
        dia = int(datos["secondPassDay"])
        if not 2 <= dia <= 28:
            raise error(422, "VALIDATION", "El día de la segunda pasada debe estar entre 2 y 28.")
        a["secondPassDay"] = dia
    repo().put("ajustes", "general", a)
    bitacora(usuario, "ajustes", a)
    return ajustes()


# ---------------------------------------------------------------- snapshot
def _registro(cliente_id: str, periodo: str) -> dict:
    return repo().get("registros", f"{cliente_id}|{periodo}") or {
        "status": "pending", "documents": 0, "loaded": 0, "api": 0, "difference": 0}


def snapshot(periodo: str) -> dict:
    periodo_sii(periodo)
    cs = clientes()
    almacen = AlmacenRepo()
    regs = {}
    for c in cs:
        r = dict(_registro(c["id"], periodo))
        r["api"] = almacen.llamadas_mes(c["laudusVatId"])
        regs[c["id"]] = r
    hist = sorted((h for h in repo().list("historial") if h.get("period") == periodo),
                  key=lambda h: h["date"], reverse=True)
    return {"clients": cs, "periods": {periodo: regs}, "history": hist,
            "schedules": sorted(repo().list("programaciones"), key=lambda s: (s["date"], s["time"])),
            "settings": ajustes()}


def historial(periodo: str) -> list[dict]:
    return snapshot(periodo)["history"]


# ---------------------------------------------------------------- cargas
def previsualizar(ids: list[str], periodo: str) -> dict:
    periodo_sii(periodo)
    almacen = AlmacenRepo()
    out = []
    for id_ in ids:
        c = repo().get("clientes", id_)
        if not c:
            continue
        ya = [f for k, f in almacen.cargados(id_).items()
              if f.get("periodo") == periodo_sii(periodo) and not k.startswith("ANULADO|")]
        usado = almacen.llamadas_mes(c["laudusVatId"])
        issues = []
        if not c.get("active"):
            issues.append("Cliente desactivado")
        if not c.get("siiConfigured"):
            issues.append("Falta la clave del SII")
        if usado > 1900:
            issues.append("Cuota de Laudus casi agotada")
        out.append({"id": id_, "eligible": not issues, "found": None, "alreadyLoaded": len(ya),
                    "pending": None, "quota": {"used": usado, "limit": 2000, "estimatedAdditional": None},
                    "issues": issues})
    return {"period": periodo, "clients": out}


def crear_carga(ids: list[str], periodo: str, usuario: str, idem: str | None = None,
                accion: str = "cargar", archivos_subidos: dict | None = None, origen: str = "manual") -> dict:
    periodo_sii(periodo)
    if accion not in ("cargar", "simular", "revertir"):
        raise error(422, "VALIDATION", "Acción no válida.")
    if idem:
        previas = repo().list("cargas", idemKey=idem)
        if previas:
            return previas[0]
    elegidos = []
    for id_ in dict.fromkeys(ids):
        c = repo().get("clientes", id_)
        if not c or not c.get("active"):
            continue
        if accion != "revertir" and not archivos_subidos and not c.get("siiConfigured"):
            continue
        elegidos.append({"id": id_, "name": c["name"], "status": "queued", "loaded": 0, "pending": 0})
    if not elegidos:
        raise error(422, "NO_ELIGIBLE", "No hay clientes aptos (activos y con clave del SII).")
    id_carga = f"{ahora():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
    carga = {"id": id_carga, "status": "queued", "stage": "queued", "period": periodo, "action": accion,
             "origin": origen, "clients": elegidos, "issues": [], "createdBy": usuario,
             "createdAt": ahora().isoformat(), "idemKey": idem, "files": archivos_subidos or None}
    repo().put("cargas", id_carga, carga)
    bitacora(usuario, f"carga_{accion}", {"carga": id_carga, "clientes": [c["id"] for c in elegidos], "periodo": periodo})
    return carga


def obtener_carga(id_: str) -> dict:
    c = repo().get("cargas", id_)
    if not c:
        raise error(404, "NOT_FOUND", "Carga no encontrada.")
    return c


def documentos_carga(id_: str) -> list[dict]:
    carga = obtener_carga(id_)
    out = []
    for cl in carga["clients"]:
        corrida = repo().get("corridas", cl.get("runId", "")) if cl.get("runId") else None
        for d in (corrida or {}).get("documentos", []):
            out.append({"clientId": cl["id"], **d})
    return out


def guardar_archivos(cliente_id: str, periodo: str, compras: str | None, ventas: str | None) -> dict:
    rutas = {}
    for op, texto in (("COMPRA", compras), ("VENTA", ventas)):
        if texto:
            ruta = f"subidos/{cliente_id}/{periodo_sii(periodo)}_{op}_{ahora():%Y%m%d-%H%M%S}.csv"
            archivos().put(ruta, texto)
            rutas[op] = ruta
    if not rutas:
        raise error(422, "VALIDATION", "Sube al menos un archivo CSV del RCV.")
    return rutas


# ---------------------------------------------------------------- ejecución (worker)
def _guardar_carga(carga: dict) -> None:
    repo().put("cargas", carga["id"], carga)


def ejecutar_carga(id_: str) -> dict:
    """Corre cada cliente de la carga, uno a la vez. Lo llama el worker (Cloud Run Job o hilo local)."""
    carga = obtener_carga(id_)
    if carga["status"] not in ("queued",):
        return carga
    carga["status"], carga["startedAt"] = "running", ahora().isoformat()
    _guardar_carga(carga)
    try:
        usuario_l, clave_l = _laudus_cred()
    except HTTPException as e:
        carga["status"], carga["issues"] = "failed", [e.detail["message"]]
        _guardar_carga(carga)
        return carga
    almacen = AlmacenRepo()
    p_sii = periodo_sii(carga["period"])
    tipos = _tipos()
    alertas_total = []
    for cl in carga["clients"]:
        c = repo().get("clientes", cl["id"])
        cliente = Cliente(rut_guion(c["rut"]), c["name"], c["laudusVatId"])
        cl["status"] = "running"
        _guardar_carga(carga)
        if carga["action"] == "revertir":
            res = revertir(cliente, p_sii, almacen, usuario_l, clave_l, corrida_id=carga.get("revertRunId"))
            restantes = [f for k, f in almacen.cargados(cliente.rut_sii).items()
                         if f.get("periodo") == p_sii and not k.startswith("ANULADO|")]
            cl.update(status="completed" if not res["no_revertidos"] else "partial",
                      loaded=len(restantes), reverted=len(res["revertidos"]), notReverted=res["no_revertidos"])
            reg = _registro(c["id"], carga["period"]) | {"status": "pending" if not restantes else "review",
                                                         "loaded": len(restantes)}
            repo().put("registros", f"{c['id']}|{carga['period']}", reg)
            _historial(c, carga, len(res["revertidos"]),
                       f"Reversa: {len(res['revertidos'])} eliminados" + (f", {len(res['no_revertidos'])} no se pudieron" if res["no_revertidos"] else ""),
                       "completed")
            _guardar_carga(carga)
            continue

        def avanzar(etapa, datos=None, cl=cl):
            carga["stage"] = etapa
            if datos:
                cl.update(datos)
            _guardar_carga(carga)

        archivos_cli = None
        if carga.get("files"):
            archivos_cli = {op: archivos().get(ruta) for op, ruta in carga["files"].items()}
        clave_sii = None if archivos_cli else secretos().get(f"sii-{c['id']}")
        corrida = Corrida(cliente, p_sii, almacen, usuario_l, clave_l, tipos,
                          simular=carga["action"] == "simular", al_avanzar=avanzar)
        res = corrida.ejecutar(clave_sii=clave_sii, archivos=archivos_cli)
        estado = ESTADO_REGISTRO.get(res["estado"], "review")
        en_laudus = sum(1 for d in res["documentos"] if d["estado"] in ("cargado", "duplicado"))
        nuevos = sum(1 for d in res["documentos"] if d["estado"] == "cargado")
        por_cargar = sum(1 for d in res["documentos"] if d["estado"] == "simulado")
        # documentos que no entraron o quedaron con observación (p. ej. NC de compra: carga manual)
        observados = [{"key": d["llave"], "status": d["estado"], "message": d["mensaje"]}
                      for d in res["documentos"] if d["estado"] == "rechazado" or (d["estado"] == "cargado" and d["mensaje"])]
        dif = res["resumen"].get("cuadratura", {}).get("diferencias", {})
        diferencia = sum(abs((v["rcv"] or {}).get("total", 0) - (v["laudus"] or {}).get("total", 0)) for v in dif.values())
        reg = {"status": estado, "documents": res["resumen"].get("documentos_rcv", 0), "loaded": en_laudus,
               "api": res["llamadas_mes"], "difference": diferencia, "lastRun": res["id"],
               "alerts": res["alertas"], "newSuppliers": res["resumen"].get("proveedores_nuevos", {}),
               "issuesDocs": observados[:100], "issuesCount": len(observados),
               "toLoad": por_cargar, "updatedAt": ahora().isoformat()}
        if carga["action"] == "simular":
            reg = _registro(c["id"], carga["period"]) | {"simulation": reg}
        repo().put("registros", f"{c['id']}|{carga['period']}", reg)
        cl.update(status=estado, loaded=nuevos, pending=0, runId=res["id"], alerts=res["alertas"], toLoad=por_cargar)
        _historial(c, carga, nuevos, MENSAJES.get(estado, estado) if carga["action"] != "simular" else "Simulación", estado)
        alertas_total += [a | {"name": c["name"]} for a in res["alertas"]]
        _guardar_carga(carga)
    estados = {cl["status"] for cl in carga["clients"]}
    carga["status"] = "completed" if estados <= {"completed", "pending"} else "partial"
    carga["stage"], carga["finishedAt"] = "done", ahora().isoformat()
    _guardar_carga(carga)
    enviar_resumen(carga, alertas_total)
    return carga


def _historial(c: dict, carga: dict, documentos: int, mensaje: str, estado: str) -> None:
    id_ = f"{carga['id']}-{c['id']}"
    repo().put("historial", id_, {"id": id_, "clientId": c["id"], "name": c["name"], "period": carga["period"],
                                  "documents": documentos, "date": ahora().isoformat(), "message": mensaje,
                                  "status": estado, "loadId": carga["id"], "action": carga["action"]})


def enviar_resumen(carga: dict, alertas: list[dict]) -> None:
    """Correo con el resumen de la corrida y sus alertas (si hay SMTP y destinatarios configurados)."""
    destinos = ajustes().get("alertEmails") or []
    if not (config.SMTP_HOST and destinos):
        return
    lineas = [f"Período {carga['period']} · acción {carga['action']} · estado {carga['status']}", ""]
    lineas += [f"- {cl['name']}: {cl['status']} ({cl.get('loaded', 0)} documentos)" for cl in carga["clients"]]
    if alertas:
        lineas += ["", "Alertas:"] + [f"- {a['name']}: [{a['tipo']}] {a['mensaje']}" for a in alertas]
    msg = EmailMessage()
    msg["Subject"] = f"{'⚠ ' if alertas else ''}Carga RCV {carga['period']}: {carga['status']}"
    msg["From"], msg["To"] = config.SMTP_USER, ", ".join(destinos)
    msg.set_content("\n".join(lineas))
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as s:
            s.starttls()
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
    except Exception as e:  # el correo no debe tumbar la corrida
        carga.setdefault("issues", []).append(f"No se pudo enviar el correo: {e}")
        _guardar_carga(carga)


# ---------------------------------------------------------------- programación
def crear_programacion(datos: dict, usuario: str) -> dict:
    label = (datos.get("label") or "").strip()
    if not label or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", datos.get("date", "")) or not re.fullmatch(r"\d{2}:\d{2}", datos.get("time", "")):
        raise error(422, "VALIDATION", "Completa nombre, fecha y hora.")
    id_ = uuid.uuid4().hex[:10]
    s = {"id": id_, "label": label[:100], "date": datos["date"], "time": datos["time"], "timeZone": config.ZONA,
         "clientIds": datos.get("clientIds") or [], "period": datos.get("period") or "", "enabled": True,
         "executed": False}
    repo().put("programaciones", id_, s)
    bitacora(usuario, "programacion_creada", s)
    return s


def pausar_programacion(id_: str, enabled: bool, usuario: str) -> dict:
    s = repo().get("programaciones", id_)
    if not s:
        raise error(404, "NOT_FOUND", "Programación no encontrada.")
    s["enabled"] = bool(enabled)
    repo().put("programaciones", id_, s)
    return s


def tick(momento: datetime | None = None) -> list[str]:
    """Lo llama Cloud Scheduler cada hora. Lanza la carga del día 1 y las programaciones vencidas."""
    t = momento or ahora()
    lanzadas = []
    activos = [c["id"] for c in clientes() if c["active"] and c["siiConfigured"]]
    if t.day == 1 and t.hour >= 6 and activos:
        p = periodo_anterior(t)
        clave = f"auto-dia1-{p}"
        if not repo().list("cargas", idemKey=clave):
            lanzadas.append(crear_carga(activos, p, "sistema", clave, origen="dia1")["id"])
    dia2 = ajustes().get("secondPassDay", 10)
    if t.day == dia2 and t.hour >= 6 and activos:
        p = periodo_anterior(t)
        clave = f"auto-segunda-{p}"
        if not repo().list("cargas", idemKey=clave):
            lanzadas.append(crear_carga(activos, p, "sistema", clave, origen="segunda_pasada")["id"])
    for s in repo().list("programaciones"):
        if not s.get("enabled") or s.get("executed"):
            continue
        cuando = datetime.fromisoformat(f"{s['date']}T{s['time']}").replace(tzinfo=ZONA)
        if cuando <= t and activos:
            ids = s.get("clientIds") or activos
            p = s.get("period") or periodo_anterior(cuando)
            lanzadas.append(crear_carga(ids, p, "sistema", f"prog-{s['id']}", origen="programada")["id"])
            s["executed"] = True
            repo().put("programaciones", s["id"], s)
    return lanzadas
