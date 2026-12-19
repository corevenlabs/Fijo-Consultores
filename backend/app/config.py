"""Configuración por variables de entorno.

MODO=local  → datos en backend/estado (JSON), secretos en un archivo local, corridas en un hilo.
MODO=gcp    → Firestore, Secret Manager, Cloud Storage y Cloud Run Jobs del proyecto de Fijo.
"""
import os
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
RAIZ_REPO = BACKEND.parent

MODO = os.environ.get("MODO", "local")
PROYECTO = os.environ.get("GCP_PROJECT", "")
REGION = os.environ.get("GCP_REGION", "southamerica-west1")
JOB_WORKER = os.environ.get("JOB_WORKER", "fijo-worker")
BUCKET = os.environ.get("BUCKET", "")
SESSION_SECRET = os.environ.get("SESSION_SECRET", "solo-desarrollo-cambiar")
TICK_TOKEN = os.environ.get("TICK_TOKEN", "")          # lo envía Cloud Scheduler a /api/internal/tick
COOKIE_SEGURA = MODO == "gcp"
SESION_HORAS = int(os.environ.get("SESION_HORAS", "12"))
CARPETA_LOCAL = Path(os.environ.get("CARPETA_LOCAL", BACKEND / "estado"))
FRONT_BUILD = Path(os.environ.get("FRONT_BUILD", RAIZ_REPO / "build"))
TIPOS_DOCUMENTO = BACKEND / "config" / "tipos_documento.json"
ZONA = "America/Santiago"

# Alertas por correo (opcional): SMTP, por ejemplo Gmail con contraseña de aplicación.
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
