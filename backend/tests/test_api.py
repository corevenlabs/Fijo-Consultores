"""Pruebas de la API de punta a punta (modo local, Laudus falso, sin SII: carga por archivo).

  cd backend && .venv/Scripts/python -m unittest discover -s tests -v
"""
import os
import shutil
import tempfile
import unittest

TMP = tempfile.mkdtemp()
os.environ.update(MODO="local", CARPETA_LOCAL=TMP, FRONT_BUILD=os.path.join(TMP, "sin-front"), TICK_TOKEN="t0k")

from fastapi.testclient import TestClient  # noqa: E402

from app import main, servicio  # noqa: E402
from app.seguridad import crear_usuario  # noqa: E402
from rcv_laudus import corrida as motor  # noqa: E402
from test_corrida import COMPRAS, VENTAS, LaudusFalso  # noqa: E402

FALSO = LaudusFalso()
motor.SesionLaudus = lambda *a, **k: FALSO
main.lanzar = servicio.ejecutar_carga                      # síncrono en las pruebas
from test_corrida import TIPOS  # noqa: E402
servicio._tipos = lambda: TIPOS
servicio.verificar_acceso = lambda *a: []  # sin red en las pruebas


class API(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        crear_usuario("eduardo", "Eduardo Prueba", "clave-muy-segura")
        cls.c = TestClient(main.app)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TMP, ignore_errors=True)

    def entrar(self):
        r = self.c.post("/api/auth/login", json={"username": "eduardo", "password": "clave-muy-segura"})
        self.assertEqual(r.status_code, 200)
        self.h = {"X-CSRF-Token": r.json()["csrfToken"]}

    def test_1_sin_sesion_y_login_malo(self):
        c = TestClient(main.app)
        self.assertEqual(c.get("/api/dashboard?period=2025-11").status_code, 401)
        self.assertEqual(c.post("/api/auth/login", json={"username": "eduardo", "password": "x"}).status_code, 401)

    def test_2_flujo_completo(self):
        self.entrar()
        # sin CSRF no se puede modificar
        self.assertEqual(self.c.post("/api/clients", json={"name": "X", "rut": "1-9"}).status_code, 403)
        # RUT inválido
        r = self.c.post("/api/clients", json={"name": "Cliente Uno", "rut": "11.111.111-2"}, headers=self.h)
        self.assertEqual(r.status_code, 422)
        r = self.c.post("/api/clients", json={"name": "Cliente Uno", "rut": "11.111.111-1",
                                              "siiPassword": "secreta", "laudusVatId": "99.999.999-9"}, headers=self.h)
        self.assertEqual(r.status_code, 201, r.text)
        cli = r.json()
        self.assertTrue(cli["siiConfigured"])
        self.assertNotIn("siiPassword", cli)
        self.assertEqual(self.c.post("/api/clients", json={"name": "Otro", "rut": "11111111-1"}, headers=self.h).status_code, 409)

        # cuenta de Laudus
        self.c.put("/api/settings/laudus", json={"user": "u", "password": "p"}, headers=self.h)

        # carga por archivo (respaldo)
        r = self.c.post(f"/api/clients/{cli['id']}/rcv", data={"period": "2025-11"},
                        files={"compras": ("c.csv", COMPRAS), "ventas": ("v.csv", VENTAS)}, headers=self.h)
        self.assertEqual(r.status_code, 202, r.text)
        carga = self.c.get(f"/api/loads/{r.json()['id']}").json()
        self.assertEqual(carga["status"], "completed", carga)
        snap = self.c.get("/api/dashboard?period=2025-11").json()
        reg = snap["periods"]["2025-11"][cli["id"]]
        self.assertEqual((reg["status"], reg["documents"], reg["loaded"]), ("completed", 4, 4))
        self.assertEqual(len(snap["history"]), 1)
        self.assertEqual(len(FALSO.compras), 3)

        # reversa
        r = self.c.post("/api/loads/revert", json={"clientId": cli["id"], "period": "2025-11"},
                        headers={**self.h, "Idempotency-Key": "rev-1"})
        self.assertEqual(r.status_code, 202)
        self.assertEqual(FALSO.compras, {})
        reg = self.c.get("/api/dashboard?period=2025-11").json()["periods"]["2025-11"][cli["id"]]
        self.assertEqual((reg["status"], reg["loaded"]), ("pending", 0))

        # idempotencia: la misma clave no lanza otra carga
        r2 = self.c.post("/api/loads/revert", json={"clientId": cli["id"], "period": "2025-11"},
                         headers={**self.h, "Idempotency-Key": "rev-1"})
        self.assertEqual(r2.json()["id"], r.json()["id"])

        # desactivar borra la clave del SII
        r = self.c.patch(f"/api/clients/{cli['id']}", json={"active": False}, headers=self.h)
        self.assertFalse(r.json()["siiConfigured"])

    def test_3_tick(self):
        self.assertEqual(self.c.post("/api/internal/tick").status_code, 403)
        self.assertEqual(self.c.post("/api/internal/tick", headers={"X-Tick-Token": "t0k"}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
