"""El SII (descarga por la página del RCV) entrega las filas sin la línea de títulos.

Fila de ventas con la misma forma que una real de 2026-11 (datos inventados).
"""
import unittest

from rcv_laudus.rcv_parser import ErrorArchivo, leer_rcv, normalizar_csv

FILA_VENTA = ";".join([
    "1", "33", "Del Giro", "11111111-1", "CLIENTE DE PRUEBA SPA", "7", "05/11/2026", "05/11/2026 10:21:15",
    "", "", "0", "330000", "62700", "392700", "0", "0", "0", "0", "0", "-", "0", "0", "0", "0", "0",
    "", "", "", "0", "", "0", "2", "0", "0", "0", "", "", "", "12345678", "", "", "", "", "",
])
FILA_COMPRA = ";".join([
    "1", "33", "Del Giro", "22222222-2", "PROVEEDOR DE PRUEBA LTDA", "15", "10/11/2026", "10/11/2026 09:00:00",
    "", "0", "100000", "19000", "0", "", "119000", "0", "0", "0", "0", "0", "0", "0", "0", "", "", "", "",
])


class SinEncabezado(unittest.TestCase):
    def test_ventas_como_las_entrega_el_sii(self):
        texto = "\n" + FILA_VENTA + "\n" + FILA_VENTA.replace(";7;", ";8;", 1)
        docs, errores = leer_rcv(texto, "202611", "VENTA")
        self.assertEqual(errores, [])
        self.assertEqual([d.folio for d in docs], [7, 8] if isinstance(docs[0].folio, int) else ["7", "8"])
        d = docs[0]
        self.assertEqual((d.tipo_doc, d.rut_contraparte), (33, "11111111-1") if isinstance(d.tipo_doc, int) else ("33", "11111111-1"))
        self.assertEqual((d.monto_neto, d.monto_iva, d.monto_total), (330000, 62700, 392700))

    def test_compras_sin_encabezado(self):
        docs, errores = leer_rcv(FILA_COMPRA, "202611", "COMPRA")
        self.assertEqual(errores, [])
        self.assertEqual((docs[0].rut_contraparte, docs[0].monto_iva, docs[0].monto_total), ("22222222-2", 19000, 119000))

    def test_normalizar_no_duplica_titulos(self):
        una = normalizar_csv("\n" + FILA_VENTA, "VENTA")
        self.assertEqual(normalizar_csv(una, "VENTA"), una)
        self.assertEqual(normalizar_csv("\n\n", "VENTA"), "")

    def test_sin_titulos_y_sin_operacion_es_error_claro(self):
        with self.assertRaises(ErrorArchivo):
            leer_rcv(FILA_VENTA, "202611")


if __name__ == "__main__":
    unittest.main()
