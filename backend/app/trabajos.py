"""Lanza la ejecución de una carga.

local: un hilo en el mismo proceso.
gcp:   una ejecución del Cloud Run Job (JOB_WORKER) con el id de la carga.
"""
import threading

from . import config


def lanzar(id_carga: str) -> None:
    if config.MODO != "gcp":
        from .servicio import ejecutar_carga

        threading.Thread(target=ejecutar_carga, args=(id_carga,), daemon=True).start()
        return
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    cred, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    url = (f"https://run.googleapis.com/v2/projects/{config.PROYECTO}/locations/{config.REGION}"
           f"/jobs/{config.JOB_WORKER}:run")
    cuerpo = {"overrides": {"containerOverrides": [{"args": ["--carga", id_carga]}]}}
    r = AuthorizedSession(cred).post(url, json=cuerpo, timeout=30)
    r.raise_for_status()
