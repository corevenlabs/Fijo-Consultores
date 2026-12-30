"""Lógica de la corrida por cliente y período: SII → CSV → Laudus.

Pasos:
 1. Obtener el detalle del RCV (descarga del SII o archivo subido como respaldo).
 2. Leer y validar el CSV.
 3. Entrar a la empresa en Laudus y revisar la cuota.
 4. Ver lo ya cargado (registro propio + Laudus) para no duplicar.
 5. Crear los proveedores y clientes que falten.
 6. Crear los documentos nuevos y guardar su id de Laudus (para la reversa).
 7. Cuadrar contra el CSV y la conciliación SII de Laudus.
 8. Registrar la corrida y sus alertas.

Con simular=True hace todo menos escribir en Laudus.
"""
from __future__ import annotations

import calendar
from datetime import datetime

from . import mapper
from .almacen import AlmacenLocal
from .laudus_client import ErrorLaudus, SesionLaudus, campo
from .modelos import COMPRA, VENTA, Alerta, Cliente, Documento, ResultadoDoc
from .rcv_parser import ErrorArchivo, leer_rcv, totales
from .sii_client import ClaveInvalida, ErrorSII, descargar_rcv

CUOTA_MENSUAL = 2000
LLAMADAS_FIJAS = 16  # login, listados, bodega/productos de venta, conciliación (estimación conservadora)


def _rango_periodo(periodo: str) -> tuple[str, str]:
    a, m = int(periodo[:4]), int(periodo[4:])
    return f"{a}-{m:02d}-01T00:00:00", f"{a}-{m:02d}-{calendar.monthrange(a, m)[1]}T23:59:59"


class Corrida:
    def __init__(self, cliente: Cliente, periodo: str, almacen: AlmacenLocal,
                 laudus_usuario: str, laudus_clave: str, tipos: dict[str, int],
                 simular: bool = False, al_avanzar=None):
        self.cliente, self.periodo, self.almacen = cliente, periodo, almacen
        self.al_avanzar = al_avanzar or (lambda etapa, datos=None: None)
        self.tipos = tipos
        self.inverso = {v: k for k, v in tipos.items()}  # docTypeId -> "COMPRA:33"
        self.simular = simular
        self.id = f"{datetime.now():%Y%m%d-%H%M%S}_{cliente.rut_sii}_{periodo}"
        self.laudus = SesionLaudus(laudus_usuario, laudus_clave, cliente.laudus_vatid,
                                   contar=almacen.sumar_llamadas)
        self.alertas: list[Alerta] = []
        self.resultados: list[ResultadoDoc] = []
        self.creados_en_esta_corrida: list[tuple[str, str, int]] = []  # (llave, operacion, id)
        self.resumen: dict = {}

    # ------------------------------------------------------------------
    def alerta(self, tipo: str, mensaje: str) -> None:
        self.alertas.append(Alerta(tipo, self.cliente.rut_sii, self.periodo, mensaje))

    def ejecutar(self, clave_sii: str | None = None, archivos: dict[str, str] | None = None) -> dict:
        inicio = datetime.now()
        estado = "error"
        try:
            self.al_avanzar("download")
            csvs = self._obtener(clave_sii, archivos)
            self.al_avanzar("validation")
            docs = self._leer(csvs)
            if docs is not None:
                estado = self._cargar(docs)
        except Exception as e:  # cualquier falla imprevista queda registrada y alertada
            self.alerta("falla_laudus" if isinstance(e, ErrorLaudus) else "no_ejecutada", f"{type(e).__name__}: {e}")
        corrida = {
            "id": self.id,
            "cliente": self.cliente.rut_sii,
            "nombre": self.cliente.nombre,
            "empresa_laudus": self.cliente.laudus_vatid,
            "periodo": self.periodo,
            "simulacion": self.simular,
            "inicio": inicio.isoformat(timespec="seconds"),
            "fin": datetime.now().isoformat(timespec="seconds"),
            "estado": estado,
            "llamadas_laudus": self.laudus.llamadas,
            "llamadas_mes": self.almacen.llamadas_mes(self.cliente.laudus_vatid),
            "resumen": self.resumen,
            "alertas": [a.__dict__ for a in self.alertas],
            "documentos": [r.__dict__ for r in self.resultados],
        }
        self.almacen.guardar_corrida(corrida)
        return corrida

    # -- 1 y 2 -------------------------------------------------------------
    def _obtener(self, clave_sii: str | None, archivos: dict[str, str] | None) -> dict[str, str] | None:
        if archivos:
            csvs = archivos
        else:
            try:
                csvs = descargar_rcv(self.cliente.rut_sii, clave_sii or "", self.periodo)
            except ClaveInvalida as e:
                self.alerta("falla_sii", str(e))
                return None
            except ErrorSII as e:
                self.alerta("falla_sii", str(e))
                return None
        for op, texto in csvs.items():
            self.almacen.guardar_csv(self.cliente.rut_sii, self.periodo, op, texto)
        return csvs

    def _leer(self, csvs: dict[str, str] | None) -> list[Documento] | None:
        if csvs is None:
            return None
        docs: list[Documento] = []
        for op, texto in csvs.items():
            try:
                leidos, errores = leer_rcv(texto, self.periodo, op)
            except ErrorArchivo as e:
                self.alerta("archivo", f"{op}: {e}")
                return None
            for err in errores:
                self.resultados.append(ResultadoDoc(f"{op}|fila", "rechazado", err))
            if errores:
                self.alerta("rechazados", f"{op}: {len(errores)} filas no se pudieron leer")
            docs.extend(leidos)
        self.resumen["rcv"] = {op: totales([d for d in docs if d.operacion == op]) for op in (COMPRA, VENTA)}
        self.resumen["documentos_rcv"] = len(docs)
        return docs

    # -- 3 a 7 ---------------------------------------------------------------
    def _cargar(self, docs: list[Documento]) -> str:
        if not docs:
            self.resumen["nota"] = "sin movimientos en el período"
            return "ok"
        try:
            self.laudus.login()
        except ErrorLaudus as e:
            self.alerta("falla_laudus", f"no se pudo ingresar a la empresa {self.cliente.laudus_vatid}: {e}")
            return "error"

        existentes = self._existentes(docs)
        # las notas de crédito al final: Laudus exige que la factura que corrigen ya exista
        nuevos = sorted((d for d in docs if d.llave not in existentes), key=lambda d: d.tipo_doc in mapper.NOTA_CREDITO)
        for d in docs:
            if d.llave in existentes:
                self.resultados.append(ResultadoDoc(d.llave, "duplicado", "ya estaba en Laudus"))

        proveedores, clientes = self._contrapartes()
        faltan_prov = {d.rut_contraparte: d.razon_social for d in nuevos
                       if d.operacion == COMPRA and d.rut_contraparte not in proveedores}
        faltan_cli = {d.rut_contraparte: d.razon_social for d in nuevos
                      if d.operacion == VENTA and d.rut_contraparte not in clientes}

        # cuota: no cargar a medias
        necesarias = (LLAMADAS_FIJAS + len(nuevos) + len(faltan_prov) + (1 if faltan_cli else 0)
                      + sum(1 for d in nuevos if mapper.revisar_asiento(d)))
        disponibles = CUOTA_MENSUAL - self.almacen.llamadas_mes(self.cliente.laudus_vatid)
        self.resumen["cuota"] = {"necesarias": necesarias, "disponibles": disponibles}
        if not self.simular and necesarias > disponibles:
            self.alerta("cuota", f"se necesitan ~{necesarias} llamadas y quedan {disponibles}: no se cargó")
            return "cuota"

        if self.simular:
            self.resumen["proveedores_nuevos"] = faltan_prov
            self.resumen["clientes_nuevos"] = faltan_cli
            for d in nuevos:
                try:
                    mapper.a_dto(d, self.tipos, 0)
                    self.resultados.append(ResultadoDoc(d.llave, "simulado", "se cargaría"))
                except mapper.SinMapeo as e:
                    self.resultados.append(ResultadoDoc(d.llave, "rechazado", str(e)))
            return "simulado"

        cfg_ventas = None
        if any(d.operacion == VENTA for d in nuevos):
            try:
                cfg_ventas = self.laudus.preparar_ventas()
            except ErrorLaudus as e:
                self.alerta("falla_laudus", f"no se pudo preparar bodega/productos para ventas: {e}")
                nuevos = [d for d in nuevos if d.operacion != VENTA]
        anulados = {k[len("ANULADO|"):]: v for k, v in self.almacen.cargados(self.cliente.rut_sii).items()
                    if k.startswith("ANULADO|")}
        proveedores.update(self._crear_proveedores(faltan_prov))
        clientes.update(self._crear_clientes(faltan_cli, clientes))
        self.resumen["proveedores_nuevos"] = faltan_prov  # el panel los muestra "sin cuenta"

        estado = "ok"
        self.al_avanzar("upload", {"pending": len(nuevos), "loaded": 0})
        for n, d in enumerate(nuevos, 1):
            contraparte = proveedores.get(d.rut_contraparte) if d.operacion == COMPRA else clientes.get(d.rut_contraparte)
            if not contraparte:
                self.resultados.append(ResultadoDoc(d.llave, "rechazado", "no se pudo crear la contraparte"))
                continue
            try:
                dto = mapper.a_dto(d, self.tipos, contraparte, cfg_ventas,
                                   getattr(self, "cuentas_proveedor", {}).get(contraparte))
                if d.operacion == VENTA and d.llave in anulados:
                    # Se había revertido (anulado): se reusa el mismo documento.
                    resp = self.laudus.reactivar_venta(anulados[d.llave]["laudus_id"], dto)
                    self.almacen.quitar_cargado(self.cliente.rut_sii, f"ANULADO|{d.llave}")
                else:
                    resp = self.laudus.crear_compra(dto) if d.operacion == COMPRA else self.laudus.crear_venta(dto)
                id_ = campo(resp, "purchaseInvoiceId" if d.operacion == COMPRA else "salesInvoiceId")
                self.almacen.registrar_cargado(self.cliente.rut_sii, d.llave, {
                    "laudus_id": id_, "operacion": d.operacion, "periodo": self.periodo,
                    "corrida": self.id, "fecha": datetime.now().isoformat(timespec="seconds"),
                    "empresa_laudus": self.cliente.laudus_vatid,
                })
                self.creados_en_esta_corrida.append((d.llave, d.operacion, id_))
                self.resultados.append(ResultadoDoc(d.llave, "cargado", self._revisar_asiento(d, resp), id_))
                if n % 10 == 0:
                    self.al_avanzar("upload", {"pending": len(nuevos) - n, "loaded": n})
            except mapper.SinMapeo as e:
                self.resultados.append(ResultadoDoc(d.llave, "rechazado", str(e)))
            except ErrorLaudus as e:
                if e.mes_bloqueado:
                    self.alerta("falla_laudus", f"mes bloqueado en Laudus: se deshace lo cargado en esta corrida ({e})")
                    self._deshacer_corrida()
                    return "mes_bloqueado"
                if "ya existe" in str(e).lower():
                    # Laudus ya lo tiene (cargado a mano o fuera del rango de fechas revisado).
                    self.resultados.append(ResultadoDoc(d.llave, "duplicado", "Laudus indica que ya existe"))
                    continue
                self.resultados.append(ResultadoDoc(d.llave, "rechazado", str(e)))

        observados = [r for r in self.resultados if r.estado == "cargado" and r.mensaje]
        if observados:
            self.alerta("impuestos", f"{len(observados)} compras quedaron en Laudus con un total distinto al del RCV "
                                     "(otros impuestos o petróleo): revisar su asiento")
            estado = "con_observaciones"
        rechazados = [r for r in self.resultados if r.estado == "rechazado"]
        if rechazados:
            self.alerta("rechazados", f"{len(rechazados)} documentos no se cargaron")
            estado = "con_observaciones"
        self.al_avanzar("reconciliation")
        if not self._cuadrar(docs):
            estado = "con_observaciones"
        return estado

    def _revisar_asiento(self, d: Documento, resp: dict) -> str:
        """Laudus solo registra los otros impuestos que la empresa tiene configurados y no
        avisa cuando descarta uno: se compara el asiento con el total del RCV."""
        if not mapper.revisar_asiento(d):
            return ""
        je = campo(resp, "journalEntry.journalEntryId")
        if not je:
            return "sin asiento en Laudus: revisar"
        try:
            total = self.laudus.total_asiento(je)
        except ErrorLaudus as e:
            return f"no se pudo revisar el asiento: {e}"
        if abs(total - d.monto_total) <= 1:
            return ""
        codigos = ", ".join(str(o.codigo_sii) for o in d.otros_impuestos) or "sin código"
        miles = lambda n: f"{n:,.0f}".replace(",", ".")
        return (f"el asiento de Laudus suma {miles(total)} y el RCV dice {miles(d.monto_total)}; "
                f"revisar otros impuestos ({codigos})")

    def _existentes(self, docs: list[Documento]) -> set[str]:
        llaves = set(self.almacen.cargados(self.cliente.rut_sii))
        desde = min(d.fecha_emision for d in docs).isoformat() + "T00:00:00"
        hasta = max(d.fecha_emision for d in docs).isoformat() + "T23:59:59"
        if any(d.operacion == COMPRA for d in docs):
            for f in self.laudus.compras_desde(desde, hasta):
                llaves.add(self._llave_laudus(COMPRA, f, "supplier.VATId"))
        if any(d.operacion == VENTA for d in docs):
            for f in self.laudus.ventas_desde(desde, hasta):
                if campo(f, "nullDoc"):
                    continue  # anulada: si es nuestra se reactiva al cargar
                llaves.add(self._llave_laudus(VENTA, f, "customer.VATId"))
        return llaves

    def _llave_laudus(self, op: str, fila: dict, campo_rut: str) -> str:
        # Laudus entrega el folio de compras como decimal (45254.0) y los RUT con puntos.
        tipo = self.inverso.get(campo(fila, "docType.docTypeId"), "?:?").split(":")[-1]
        if op == VENTA:
            return f"{op}|{tipo}|{_folio(campo(fila, 'docNumber'))}"
        return f"{op}|{tipo}|{_folio(campo(fila, 'docNumber'))}|{_rut_norm(campo(fila, campo_rut))}"

    def _contrapartes(self) -> tuple[dict[str, int], dict[str, int]]:
        filas = self.laudus.proveedores()
        prov = {_rut_norm(campo(f, "VATId")): campo(f, "supplierId") for f in filas}
        self.cuentas_proveedor = {campo(f, "supplierId"): campo(f, "accountExpenditure.accountId")
                                  for f in filas if campo(f, "accountExpenditure.accountId")}
        cli = {_rut_norm(campo(f, "VATId")): campo(f, "customerId") for f in self.laudus.clientes()}
        prov.pop("", None)
        cli.pop("", None)
        return prov, cli

    def _crear_proveedores(self, faltan: dict[str, str]) -> dict[str, int]:
        creados = {}
        for rut, nombre in faltan.items():
            try:
                resp = self.laudus.crear_proveedor(rut, nombre or rut)
                creados[rut] = campo(resp, "supplierId")
            except ErrorLaudus as e:
                self.alerta("rechazados", f"no se pudo crear el proveedor {rut}: {e}")
        return creados

    def _crear_clientes(self, faltan: dict[str, str], actuales: dict[str, int]) -> dict[str, int]:
        if not faltan:
            return {}
        # Laudus exige giro, dirección y comuna para un cliente; el RCV no los trae.
        # Se crean con "POR COMPLETAR" y se informan como clientes nuevos para que Fijo los complete.
        relleno = {"activityName": POR_COMPLETAR, "addressBilling": POR_COMPLETAR, "countyBilling": POR_COMPLETAR,
                   "cityBilling": POR_COMPLETAR, "address": POR_COMPLETAR, "county": POR_COMPLETAR, "city": POR_COMPLETAR}
        try:
            resp = self.laudus.crear_clientes_bulk(
                [{"VATId": r, "legalName": (n or r)[:100], "name": (n or r)[:50], **relleno} for r, n in faltan.items()])
        except ErrorLaudus as e:
            self.alerta("rechazados", f"no se pudieron crear {len(faltan)} clientes de ventas: {e}")
            return {}
        for item in resp if isinstance(resp, list) else []:
            if str(item.get("status", "")).lower() != "valid":
                motivo = str(item.get("message", "")).replace("\n", "; ")
                self.alerta("rechazados", f"no se pudo crear el cliente {item.get('name')}: {motivo}")
        _, cli = self._contrapartes()  # releer para obtener los ids
        return {r: cli[r] for r in faltan if r in cli}

    def _cuadrar(self, docs: list[Documento]) -> bool:
        en_laudus = {r.llave for r in self.resultados if r.estado in ("cargado", "duplicado")}
        esperados = totales(docs)
        logrados = totales([d for d in docs if d.llave in en_laudus])
        dif = {t: {"rcv": esperados[t], "laudus": logrados.get(t)} for t in esperados if esperados[t] != logrados.get(t)}
        self.resumen["cuadratura"] = {"ok": not dif, "diferencias": dif}
        a, m = int(self.periodo[:4]), int(self.periodo[4:])
        for op in (COMPRA, VENTA):
            try:
                self.resumen.setdefault("conciliacion_laudus", {})[op] = self.laudus.conciliacion(op, a, m)
            except ErrorLaudus as e:
                self.resumen.setdefault("conciliacion_laudus", {})[op] = f"no disponible: {e}"
        if dif:
            self.alerta("diferencias", f"la carga no cuadra con el RCV en los tipos {sorted(dif)}")
        return not dif

    def _deshacer_corrida(self) -> None:
        for llave, op, id_ in reversed(self.creados_en_esta_corrida):
            try:
                _quitar(self.laudus, self.almacen, self.cliente.rut_sii, llave, op, id_)
            except ErrorLaudus as e:
                self.alerta("falla_laudus", f"no se pudo deshacer {llave}: {e}")


def revertir(cliente: Cliente, periodo: str, almacen: AlmacenLocal, laudus_usuario: str,
             laudus_clave: str, corrida_id: str | None = None) -> dict:
    """Borra de Laudus solo lo que cargó el sistema para el cliente y período (o una corrida)."""
    laudus = SesionLaudus(laudus_usuario, laudus_clave, cliente.laudus_vatid, contar=almacen.sumar_llamadas)
    hechos, quedan = [], []
    pagadas: set | None = None
    # las notas de crédito primero: mientras existan, Laudus ve la factura como "con cobros"
    cargados = sorted(almacen.cargados(cliente.rut_sii).items(), key=lambda kv: not _es_nota_credito(kv[0]))
    for llave, info in cargados:
        if llave.startswith("ANULADO|"):
            continue
        if info.get("periodo") != periodo or (corrida_id and info.get("corrida") != corrida_id):
            continue
        id_, op = info["laudus_id"], info["operacion"]
        try:
            if op == COMPRA:
                if pagadas is None:  # una sola consulta para todas las compras del período
                    pagadas = laudus.compras_pagadas(f"{periodo[:4]}-{periodo[4:]}-01T00:00:00")
                movs = str(id_) in pagadas
            else:
                movs = laudus.cobros_venta(id_)
            if movs:
                quedan.append({"llave": llave, "motivo": "tiene pagos o cobros aplicados"})
                continue
            _quitar(laudus, almacen, cliente.rut_sii, llave, op, id_, info)
            hechos.append(llave)
        except ErrorLaudus as e:
            quedan.append({"llave": llave, "motivo": "mes bloqueado" if e.mes_bloqueado else str(e)})
    registro = {
        "id": f"{datetime.now():%Y%m%d-%H%M%S}_{cliente.rut_sii}_{periodo}_reversa",
        "cliente": cliente.rut_sii, "periodo": periodo, "tipo": "reversa", "corrida_revertida": corrida_id,
        "revertidos": hechos, "no_revertidos": quedan, "llamadas_laudus": laudus.llamadas,
    }
    almacen.guardar_corrida(registro)
    return registro


def _quitar(laudus, almacen, rut_sii: str, llave: str, op: str, id_, info: dict | None = None) -> None:
    """Compras: se borran. Ventas: Laudus solo permite anularlas; se recuerda el id
    para reactivarla si el mes se vuelve a cargar (el folio no se puede repetir)."""
    if op == COMPRA:
        laudus.borrar_compra(id_)
    else:
        laudus.anular_venta(id_)
        almacen.registrar_cargado(rut_sii, f"ANULADO|{llave}", {**(info or {}), "laudus_id": id_, "operacion": op})
    almacen.quitar_cargado(rut_sii, llave)


POR_COMPLETAR = "POR COMPLETAR"


def _es_nota_credito(llave: str) -> bool:
    partes = llave.split("|")
    return len(partes) > 2 and partes[1].isdigit() and int(partes[1]) in mapper.NOTA_CREDITO


def _rut_norm(valor) -> str:
    """'71.085.800-4' / '710858004' / '071085800-4' -> '71085800-4'."""
    v = str(valor or "").upper().replace(".", "").replace(" ", "").strip()
    if not v:
        return ""
    if "-" not in v and len(v) > 1:
        v = f"{v[:-1]}-{v[-1]}"
    num, _, dv = v.partition("-")
    return f"{num.lstrip('0') or '0'}-{dv}"


def _folio(valor):
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return valor
