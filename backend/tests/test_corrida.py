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
    "3;61;Del Giro;76123456-7;Copec S.A.;77;20/11/2025;21/11/2025;;0;10000;1900;0;;11900;0;0;0;0;0;;;\n"
)
VENTAS = (
    "Nro;Tipo Doc;Tipo Venta;Rut cliente;Razon Social;Folio;Fecha Docto;Fecha Recepcion;Fecha Acuse Recibo;"
    "Fecha Reclamo;Monto Exento;Monto Neto;Monto IVA;Monto total;IVA Retenido Total\n"
    "1;33;Del Giro;78999888-K;Cliente Uno SpA;500;15/11/2025;15/11/2025;;;0;200000;38000;238000;0\n"
)
TIPOS = {"COMPRA:33": 1, "COMPRA:34": 2, "COMPRA:61": 3, "VENTA:33": 11}


class LaudusFalso:
    """Imita SesionLaudus en memoria."""

    def __init__(self, *a, contar=None, **k):
        self.llamadas = 0
        self.contar = contar or (lambda v, n: None)
        self.compras, self.ventas = {}, {}
        self.prov, self.cli = {"76123456-7": 900}, {}
        self.bloquear_desde = None  # nro de documento a partir del cual el mes está bloqueado
        self.sig = 1000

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

    def ventas_desde(self, d, h): self._c(); return []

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
        self.sig += 1; tabla[self.sig] = dto; return {campo: self.sig}

    def crear_compra(self, dto): return self._crear(self.compras, dto, "purchaseInvoiceId")
    def crear_venta(self, dto): return self._crear(self.ventas, dto, "salesInvoiceId")
    def borrar_compra(self, i): self._c(); del self.compras[i]
    def borrar_venta(self, i): self._c(); del self.ventas[i]
    def pagos_compra(self, i): self._c(); return []
    def cobros_venta(self, i): self._c(); return []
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
        r = self.correr()
        self.assertEqual(r["estado"], "ok")
        self.assertEqual(len(self.falso.compras), 4)

    def test_cuota_insuficiente(self):
        self.alm.sumar_llamadas("99999999-9", 1995)
        r = self.correr()
        self.assertEqual(r["estado"], "cuota")
        self.assertEqual(self.falso.compras, {})


if __name__ == "__main__":
    unittest.main()
