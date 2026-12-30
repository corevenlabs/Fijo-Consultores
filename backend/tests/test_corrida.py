"""Pruebas sin red: CSV de ejemplo y un Laudus falso en memoria.

  python -m unittest discover -s tests -v
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from rcv_laudus import corrida as mod
from rcv_laudus.almacen import AlmacenLocal
from rcv_laudus.laudus_client import ErrorLaudus
from rcv_laudus.modelos import Cliente
from rcv_laudus.rcv_parser import leer_rcv

COMPRAS = (
    "Nro;Tipo Doc;Tipo Compra;RUT Proveedor;Razon Social;Folio;Fecha Docto;Fecha Recepcion;Fecha Acuse;"
    "Monto Exento;Monto Neto;Monto IVA Recuperable;Monto Iva No Recuperable;Codigo IVA No Rec.;Monto Total;"
    "Monto Neto Activo Fijo;IVA Activo Fijo;IVA uso Comun;Impto. Sin Derecho a Credito;IVA No Retenido;"
    "Codigo Otro Impuesto;Valor Otro Impuesto;Tasa Otro Impuesto\n"
    "1;33;Del Giro;76.123.456-7;Copec S.A.;1001;05/11/2025;06/11/2025;;0;100000;19000;0;;125000;0;0;0;0;0;28;6000;\n"
    "2;34;Del Giro;77111222-3;Molino Central;55;10/11/2025;11/11/2025;;50000;0;0;0;;50000;0;0;0;0;0;;;\n"
    "3;56;Del Giro;76123456-7;Copec S.A.;77;20/11/2025;21/11/2025;;0;10000;1900;0;;11900;0;0;0;0;0;;;\n"
)
VENTAS = (
    "Nro;Tipo Doc;Tipo Venta;Rut cliente;Razon Social;Folio;Fecha Docto;Fecha Recepcion;Fecha Acuse Recibo;"
    "Fecha Reclamo;Monto Exento;Monto Neto;Monto IVA;Monto total;IVA Retenido Total\n"
    "1;33;Del Giro;78999888-K;Cliente Uno SpA;500;15/11/2025;15/11/2025;;;0;200000;38000;238000;0\n"
)
TIPOS = {"COMPRA:33": 1, "COMPRA:34": 2, "COMPRA:56": 3, "COMPRA:61": 4, "VENTA:33": 11, "VENTA:61": 12}


class LaudusFalso:
    """Imita SesionLaudus en memoria."""

    def __init__(self, *a, contar=None, **k):
        self.llamadas = 0
        self.contar = contar or (lambda v, n: None)
        self.compras, self.ventas = {}, {}
        self.prov, self.cli = {"76123456-7": 900}, {}
        self.bloquear_desde = None  # nro de documento a partir del cual el mes está bloqueado
        self.sig = 1000
        self.asientos = {}
        self.descarta = set()  # códigos de otros impuestos que la empresa no tiene configurados

    def _c(self):
        self.llamadas += 1
        self.contar("X", 1)

    def login(self): self._c()
    def proveedores(self): self._c(); return [{"VATId": r, "supplierId": i} for r, i in self.prov.items()]
    def clientes(self): self._c(); return [{"VATId": r, "customerId": i} for r, i in self.cli.items()]

    def compras_desde(self, d, h):
        self._c()
        return [{"purchaseInvoiceId": i, "docType_docTypeId": v["docType"]["docTypeId"], "docNumber": v["docNumber"],
                 "supplier_VATId": next(r for r, s in self.prov.items() if s == v["supplier"]["supplierId"])}
                for i, v in self.compras.items()]

    def ventas_desde(self, d, h):
        self._c()
        return [{"salesInvoiceId": i, "docType_docTypeId": v["docType"]["docTypeId"], "docNumber": v["docNumber"],
                 "customer_VATId": "", "nullDoc": v.get("nullDoc", False)} for i, v in self.ventas.items()]

    def preparar_ventas(self, bodega=None): self._c(); return {"bodega": "001", "afecto": 1, "exento": 2}

    def anular_venta(self, i): self._c(); self.ventas[i]["nullDoc"] = True

    def reactivar_venta(self, i, dto): self._c(); self.ventas[i] = {**dto, "nullDoc": False}; return {"salesInvoiceId": i}

    def crear_proveedor(self, rut, nombre):
        self._c(); self.sig += 1; self.prov[rut] = self.sig; return {"supplierId": self.sig}

    def crear_clientes_bulk(self, filas):
        self._c()
        for f in filas:
            self.sig += 1; self.cli[f["VATId"]] = self.sig

    def _crear(self, tabla, dto, campo):
        self._c()
        if self.bloquear_desde is not None and len(self.compras) + len(self.ventas) >= self.bloquear_desde:
            raise ErrorLaudus(400, "/x", "El período está bloqueado")
        self.sig += 1; tabla[self.sig] = dto
        tot = dto.get("totals") or {}
        self.asientos[self.sig] = tot.get("total", 0) - sum(
            x["amount"] for x in tot.get("taxes", []) if x["SIICode"] in self.descarta)
        return {campo: self.sig, "journalEntry": {"journalEntryId": self.sig}}

    def total_asiento(self, je): self._c(); return self.asientos[je]

    def crear_compra(self, dto): return self._crear(self.compras, dto, "purchaseInvoiceId")
    def crear_venta(self, dto): return self._crear(self.ventas, dto, "salesInvoiceId")
    def borrar_compra(self, i): self._c(); del self.compras[i]
    def borrar_venta(self, i): raise AssertionError("Laudus no permite borrar ventas: se anulan")
    def pagos_compra(self, i): self._c(); return []
    def compras_pagadas(self, desde): self._c(); return getattr(self, "pagadas", set())
    def cobros_venta(self, i):
        # mientras una nota de crédito vigente apunte a la factura, Laudus la ve "con cobros"
        self._c()
        folio = self.ventas[i]["docNumber"]
        return [v for v in self.ventas.values() if not v.get("nullDoc")
                and any(r["document"] == str(folio) for r in v.get("references", []))]
    def conciliacion(self, op, a, m): self._c(); return []


class Pruebas(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.alm = AlmacenLocal(self.dir)
        self.cli = Cliente("11111111-1", "Prueba", "99999999-9")
        self.falso = LaudusFalso()
        mod.SesionLaudus = lambda *a, **k: self.falso

    def tearDown(self):
        shutil.rmtree(self.dir)

    def correr(self, simular=False):
        c = mod.Corrida(self.cli, "202511", self.alm, "u", "p", TIPOS, simular=simular)
        return c.ejecutar(archivos={"COMPRA": COMPRAS, "VENTA": VENTAS})

    def test_parser(self):
        docs, err = leer_rcv(COMPRAS, "202511")
        self.assertEqual(err, [])
        self.assertEqual(len(docs), 3)
        self.assertEqual(docs[0].rut_contraparte, "76123456-7")
        self.assertEqual(docs[0].otros_impuestos[0].codigo_sii, 28)
        self.assertEqual(docs[1].monto_exento, 50000)

    def test_carga_y_cuadra(self):
        r = self.correr()
        self.assertEqual(r["estado"], "ok", r["alertas"])
        self.assertEqual(len(self.falso.compras), 3)
        self.assertEqual(len(self.falso.ventas), 1)
        self.assertIn("77111222-3", r["resumen"]["proveedores_nuevos"])
        self.assertTrue(r["resumen"]["cuadratura"]["ok"])

    def test_no_duplica(self):
        self.correr()
        r = self.correr()
        estados = {d["estado"] for d in r["documentos"]}
        self.assertEqual(estados, {"duplicado"})
        self.assertEqual(len(self.falso.compras), 3)

    def test_simulacion_no_escribe(self):
        r = self.correr(simular=True)
        self.assertEqual(r["estado"], "simulado")
        self.assertEqual(self.falso.compras, {})

    def test_mes_bloqueado_no_deja_a_medias(self):
        self.falso.bloquear_desde = 2
        r = self.correr()
        self.assertEqual(r["estado"], "mes_bloqueado")
        self.assertEqual(self.falso.compras, {})
        self.assertEqual(self.alm.cargados(self.cli.rut_sii), {})

    def test_reversa_y_reproceso(self):
        self.correr()
        manual_id = 1  # un documento ingresado a mano no debe tocarse
        self.falso.compras[manual_id] = {"docType": {"docTypeId": 1}, "docNumber": 9, "supplier": {"supplierId": 900}}
        rev = mod.revertir(self.cli, "202511", self.alm, "u", "p")
        self.assertEqual(len(rev["revertidos"]), 4)
        self.assertEqual(list(self.falso.compras), [manual_id])
        # La venta no se borra (Laudus no lo permite): queda anulada.
        self.assertEqual([v["nullDoc"] for v in self.falso.ventas.values()], [True])
        r = self.correr()
        self.assertEqual(r["estado"], "ok")
        self.assertEqual(len(self.falso.compras), 4)
        # Al reprocesar se reactiva la misma venta (mismo folio), sin crear otra.
        self.assertEqual(len(self.falso.ventas), 1)
        venta = next(iter(self.falso.ventas.values()))
        self.assertFalse(venta["nullDoc"])
        self.assertEqual((venta["warehouse"], venta["items"][0]["VAT"]), ({"warehouseId": "001"}, 38000))

    def test_compra_con_pago_no_se_revierte(self):
        self.correr()
        pagada = next(iter(self.falso.compras))
        self.falso.pagadas = {str(pagada)}
        rev = mod.revertir(self.cli, "202511", self.alm, "u", "p")
        self.assertIn(pagada, self.falso.compras)
        self.assertEqual([q["motivo"] for q in rev["no_revertidos"]], ["tiene pagos o cobros aplicados"])

    def test_documento_en_varias_filas(self):
        # Una compra con dos otros impuestos viene en dos filas; la segunda solo trae el impuesto.
        texto = COMPRAS.splitlines()[0] + "\n" + (
            "1;33;Del Giro;76123456-7;Copec S.A.;10;05/11/2025;;;0;88422;16800;;;114700;;;;;0;27;5887;10\n"
            ";33;Del Giro;76123456-7;Copec S.A.;10;05/11/2025;;;;;;;;;;;;;;271;3591;18\n")
        docs, err = leer_rcv(texto, "202511")
        self.assertEqual((err, len(docs)), ([], 1))
        self.assertEqual([(o.codigo_sii, o.monto) for o in docs[0].otros_impuestos], [(27, 5887), (271, 3591)])

    def test_impuesto_no_registrado_en_laudus_alerta(self):
        self.falso.descarta = {"28"}
        r = self.correr()
        self.assertEqual(r["estado"], "con_observaciones")
        self.assertIn("impuestos", [a["tipo"] for a in r["alertas"]])
        obs = [d for d in r["documentos"] if d["mensaje"]]
        self.assertEqual(len(obs), 1)
        self.assertIn("revisar otros impuestos (28)", obs[0]["mensaje"])

    def test_nota_credito_compra_queda_para_carga_manual(self):
        compras = COMPRAS + "4;61;Del Giro;76123456-7;Copec S.A.;78;21/11/2025;;;0;1000;190;0;;1190;0;0;0;0;0;;;\n"
        c = mod.Corrida(self.cli, "202511", self.alm, "u", "p", TIPOS)
        r = c.ejecutar(archivos={"COMPRA": compras, "VENTA": VENTAS})
        nc = next(d for d in r["documentos"] if d["llave"].startswith("COMPRA|61|"))
        self.assertEqual(nc["estado"], "rechazado")
        self.assertIn("a mano", nc["mensaje"])
        self.assertEqual(len(self.falso.compras), 3)

    def test_nota_credito_venta(self):
        # La NC viene antes que su factura en el CSV: se carga después y en negativo, con referencia.
        ventas = VENTAS.replace("IVA Retenido Total\n", "IVA Retenido Total;Tipo Docto. Referencia;Folio Docto. Referencia\n")
        lineas = ventas.splitlines()
        ventas = "\n".join([lineas[0], "2;61;Del Giro;78999888-K;Cliente Uno SpA;501;16/11/2025;;;;0;10000;1900;11900;0;33;500",
                            lineas[1] + ";;"]) + "\n"
        c = mod.Corrida(self.cli, "202511", self.alm, "u", "p", TIPOS)
        r = c.ejecutar(archivos={"COMPRA": COMPRAS, "VENTA": ventas})
        self.assertEqual(r["estado"], "ok", r["alertas"])
        orden = [v["docType"]["docTypeId"] for v in self.falso.ventas.values()]
        self.assertEqual(orden, [11, 12])
        nc = list(self.falso.ventas.values())[1]
        self.assertEqual((nc["items"][0]["quantity"], nc["items"][0]["VAT"], nc["referenceType"]), (-1, -1900, "3"))
        self.assertEqual(nc["references"][0]["document"], "500")
        # Al revertir, la NC va primero; si no, la factura quedaría "con cobros".
        rev = mod.revertir(self.cli, "202511", self.alm, "u", "p")
        self.assertEqual(rev["no_revertidos"], [])
        self.assertTrue(all(v["nullDoc"] for v in self.falso.ventas.values()))

    def test_cuota_insuficiente(self):
        self.alm.sumar_llamadas("99999999-9", 1995)
        r = self.correr()
        self.assertEqual(r["estado"], "cuota")
        self.assertEqual(self.falso.compras, {})


if __name__ == "__main__":
    unittest.main()
