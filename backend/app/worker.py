"""Entrada del Cloud Run Job:  python -m app.worker --carga <id>
Sin --carga, ejecuta todas las cargas en cola (útil si una ejecución anterior se cortó)."""
import argparse

from .datos import repo
from .servicio import ejecutar_carga


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--carga")
    a = p.parse_args()
    ids = [a.carga] if a.carga else [c["id"] for c in repo().list("cargas", status="queued")]
    for id_ in ids:
        r = ejecutar_carga(id_)
        print(f"carga {id_}: {r['status']}")


if __name__ == "__main__":
    main()
