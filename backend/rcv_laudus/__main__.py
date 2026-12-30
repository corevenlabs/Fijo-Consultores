"""Uso en local (desde la carpeta rcv_laudus):

  python -m rcv_laudus descargar --rut 12345678-9 --periodo 202511
      Solo SII: inicia sesión (pide la clave), baja compras y ventas, guarda los CSV
      en estado/ y muestra los totales. No toca Laudus.

  python -m rcv_laudus leer --compras archivo.csv [--ventas archivo.csv] --periodo 202511
      Solo lectura de archivos (por ejemplo, los CSV de Eduardo). No toca SII ni Laudus.

  python -m rcv_laudus tipos --cliente 12345678-9
      Lista los tipos de documento de la empresa en Laudus, para llenar config/tipos_documento.json.

  python -m rcv_laudus correr --cliente 12345678-9 --periodo 202511 [--simular]
                              [--compras f.csv --ventas f.csv]
      Corrida completa. Sin archivos, descarga del SII (pide la clave).
      Con --simular no escribe en Laudus.

  python -m rcv_laudus revertir --cliente 12345678-9 --periodo 202511 [--corrida ID]

  python -m rcv_laudus corridas [--cliente 12345678-9]

Credenciales de Laudus: archivo .env (LAUDUS_USER, LAUDUS_PASSWORD). Nunca se suben al repositorio.
Clave del SII: se pide al correr (o variable SII_CLAVE); nunca se guarda.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

from .almacen import AlmacenLocal
from .corrida import Corrida, revertir
from .laudus_client import SesionLaudus
from .modelos import Cliente
from .rcv_parser import ErrorArchivo, leer_rcv, totales
from .sii_client import ErrorSII, descargar_rcv

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "config"


def _env() -> dict:
    env = dict(os.environ)
    archivo = RAIZ / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                k, v = linea.split("=", 1)
                env.setdefault(k.strip(), v.strip())
    return env


def _laudus_cred() -> tuple[str, str]:
    env = _env()
    if not env.get("LAUDUS_USER") or not env.get("LAUDUS_PASSWORD"):
        sys.exit("Faltan LAUDUS_USER y LAUDUS_PASSWORD en .env")
    return env["LAUDUS_USER"], env["LAUDUS_PASSWORD"]


def _clave_sii(rut: str) -> str:
    return _env().get("SII_CLAVE") or getpass.getpass(f"Clave SII de {rut} (no se muestra): ")


def _clientes() -> dict[str, Cliente]:
    datos = json.loads((CONFIG / "clientes.json").read_text(encoding="utf-8"))
    return {c["rut_sii"]: Cliente(**c) for c in datos}


def _cliente(rut: str) -> Cliente:
    c = _clientes().get(rut)
    if not c:
        sys.exit(f"{rut} no está en config/clientes.json")
    return c


def _tipos() -> dict[str, int]:
    datos = json.loads((CONFIG / "tipos_documento.json").read_text(encoding="utf-8"))
    return {k: v for k, v in datos.items() if not k.startswith("_") and v}


def _mostrar_totales(docs, errores) -> None:
    for op in ("COMPRA", "VENTA"):
        t = totales([d for d in docs if d.operacion == op])
        if t:
            print(f"\n{op}")
            print(f"  {'tipo':>5} {'cant':>6} {'exento':>14} {'neto':>14} {'iva':>14} {'total':>14}")
            for tipo, v in sorted(t.items()):
                print(f"  {tipo:>5} {v['cantidad']:>6} {v['exento']:>14,} {v['neto']:>14,} {v['iva']:>14,} {v['total']:>14,}")
    for e in errores:
        print("  ⚠", e)


def _archivos(args) -> dict[str, str] | None:
    out = {}
    if args.compras:
        out["COMPRA"] = Path(args.compras).read_text(encoding="utf-8-sig", errors="replace")
    if args.ventas:
        out["VENTA"] = Path(args.ventas).read_text(encoding="utf-8-sig", errors="replace")
    return out or None


def main() -> None:
    # La consola de Windows (cp1252) no imprime emojis ni algunos caracteres: se reemplazan.
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(errors="replace")
    p = argparse.ArgumentParser(prog="rcv_laudus")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("descargar"); d.add_argument("--rut", required=True); d.add_argument("--periodo", required=True)
    g = sub.add_parser("diagnosticar"); g.add_argument("--rut", required=True); g.add_argument("--periodo", required=True)
    l = sub.add_parser("leer"); l.add_argument("--compras"); l.add_argument("--ventas"); l.add_argument("--periodo", required=True)
    t = sub.add_parser("tipos"); t.add_argument("--cliente", required=True)
    c = sub.add_parser("correr")
    c.add_argument("--cliente", required=True); c.add_argument("--periodo", required=True)
    c.add_argument("--simular", action="store_true"); c.add_argument("--compras"); c.add_argument("--ventas")
    r = sub.add_parser("revertir")
    r.add_argument("--cliente", required=True); r.add_argument("--periodo", required=True); r.add_argument("--corrida")
    k = sub.add_parser("corridas"); k.add_argument("--cliente")
    args = p.parse_args()
    almacen = AlmacenLocal(RAIZ / "estado")

    if args.cmd == "diagnosticar":
        from .sii_client import SesionSII
        s = SesionSII(args.rut, reintentos=1)
        try:
            s.iniciar(_clave_sii(args.rut))
        except ErrorSII as e:
            sys.exit(f"Inicio de sesión: {e}")
        print("1. Inicio de sesión: OK")
        print("   cookies:", ", ".join(s.cookies_resumen()))
        for op in ("COMPRA", "VENTA"):
            try:
                r = s.resumen(op, args.periodo)
                filas = r.get("data") or []
                print(f"2. Resumen {op}: OK, {len(filas)} tipo(s) de documento")
                for f in filas[:10]:
                    print("     ", {k: f.get(k) for k in ("rsmnTipoDocInteger", "dcvNombreTipoDoc", "rsmnTotDoc", "rsmnMntTotal") if k in f} or f)
            except ErrorSII as e:
                vacio = any(f"código {c} " in f"{e} " for c in SesionSII.CODIGOS_RESUMEN_VACIO)
                print(f"2. Resumen {op}: " + ("sin movimientos en el mes" if vacio else f"FALLA {e}"))
            try:
                csv = s.descargar_detalle(op, args.periodo)
                lineas = csv.splitlines()
                print(f"3. Detalle {op}: OK, {len(lineas)} línea(s) en total")
                for i, l in enumerate(lineas[:4]):
                    # Solo estructura: largo y cantidad de columnas. El texto se muestra
                    # únicamente si parece encabezado (sin dígitos), para no exponer datos.
                    cols = l.split(";")
                    muestra = repr(l[:160]) if not any(ch.isdigit() for ch in l) else "(fila con datos)"
                    print(f"   línea {i + 1}: {len(l)} caracteres, {len(cols)} columnas {muestra}")
                destino = RAIZ / "estado" / f"diagnostico_{args.rut}_{args.periodo}_{op}.csv"
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_text(csv, encoding="utf-8")
                print(f"   guardado en {destino}")
                try:
                    docs, errores = leer_rcv(csv, args.periodo, op)
                except ErrorArchivo as e:
                    print(f"   lector: FALLA {e}")
                    continue
                print(f"   lector: {len(docs)} documento(s) reconocidos, {len(errores)} con error")
                for e in errores[:5]:
                    print("     ⚠", e)
            except ErrorSII as e:
                print(f"3. Detalle {op}: FALLA {e}")
        return

    if args.cmd == "descargar":
        try:
            csvs = descargar_rcv(args.rut, _clave_sii(args.rut), args.periodo)
        except ErrorSII as e:
            sys.exit(f"SII: {e}")
        docs, errores = [], []
        for op, texto in csvs.items():
            ruta = almacen.guardar_csv(args.rut, args.periodo, op, texto)
            print(f"{op}: {len(texto.splitlines())} líneas → {ruta}")
            dd, ee = leer_rcv(texto, args.periodo, op) if texto.strip() else ([], [])
            docs += dd; errores += ee
        _mostrar_totales(docs, errores)

    elif args.cmd == "leer":
        docs, errores = [], []
        for op, texto in (_archivos(args) or {}).items():
            dd, ee = leer_rcv(texto, args.periodo, op)
            docs += dd; errores += ee
        print(f"{len(docs)} documentos, {len(errores)} filas con error")
        _mostrar_totales(docs, errores)

    elif args.cmd == "tipos":
        cli = _cliente(args.cliente)
        s = SesionLaudus(*_laudus_cred(), cli.laudus_vatid, contar=almacen.sumar_llamadas)
        for f in s.tipos_documento():
            print(json.dumps(f, ensure_ascii=False))

    elif args.cmd == "correr":
        cli = _cliente(args.cliente)
        archivos = _archivos(args)
        clave = None if archivos else _clave_sii(cli.rut_sii)
        corrida = Corrida(cli, args.periodo, almacen, *_laudus_cred(), _tipos(), simular=args.simular)
        res = corrida.ejecutar(clave_sii=clave, archivos=archivos)
        cuenta: dict[str, int] = {}
        for doc in res["documentos"]:
            cuenta[doc["estado"]] = cuenta.get(doc["estado"], 0) + 1
        print(f"Corrida {res['id']}: {res['estado']}  {cuenta}  llamadas={res['llamadas_laudus']} (mes: {res['llamadas_mes']})")
        for a in res["alertas"]:
            print(f"  🔔 [{a['tipo']}] {a['mensaje']}")
        print(f"Detalle: estado/corridas/{res['id']}.json")

    elif args.cmd == "revertir":
        cli = _cliente(args.cliente)
        res = revertir(cli, args.periodo, almacen, *_laudus_cred(), corrida_id=args.corrida)
        print(f"Revertidos: {len(res['revertidos'])}  No revertidos: {len(res['no_revertidos'])}")
        for q in res["no_revertidos"]:
            print(f"  · {q['llave']}: {q['motivo']}")

    elif args.cmd == "corridas":
        for c_ in almacen.corridas(args.cliente):
            print(c_.get("id"), c_.get("estado", c_.get("tipo")), len(c_.get("alertas", [])), "alertas")


if __name__ == "__main__":
    main()
