"""Tareas de administración desde la terminal (o Cloud Shell):

  python -m app.admin crear-usuario --usuario eduardo --nombre "Eduardo ..."   (pide la contraseña)
  python -m app.admin laudus --usuario <usuario Laudus>                         (pide la contraseña)
"""
import argparse
import getpass

from .seguridad import crear_usuario
from .servicio import configurar_laudus


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("crear-usuario"); u.add_argument("--usuario", required=True); u.add_argument("--nombre", required=True)
    u.add_argument("--rol", default="admin")
    l = sub.add_parser("laudus"); l.add_argument("--usuario", required=True)
    a = p.parse_args()
    if a.cmd == "crear-usuario":
        clave = getpass.getpass("Contraseña del panel: ")
        if len(clave) < 10:
            raise SystemExit("Usa al menos 10 caracteres.")
        crear_usuario(a.usuario, a.nombre, clave, a.rol)
        print(f"Usuario {a.usuario} creado.")
    else:
        configurar_laudus(a.usuario, getpass.getpass("Contraseña de Laudus: "), "admin-cli")
        print("Cuenta de Laudus guardada en el gestor de secretos.")


if __name__ == "__main__":
    main()
