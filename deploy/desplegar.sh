#!/usr/bin/env bash
# Despliegue en el proyecto de Google Cloud de Fijo (correr desde la raíz del repo, con gcloud autenticado).
#   PROYECTO=<id-del-proyecto> ./deploy/desplegar.sh            primera vez y cada actualización
# Usa la URL *.run.app que entrega Google (uso interno, sin dominio propio).
set -euo pipefail
# Usa el perfil de gcloud "fijo" (cuenta ventas@corevenlabs.com) solo durante este script;
# el perfil activo del computador no cambia.
export CLOUDSDK_ACTIVE_CONFIG_NAME="${PERFIL:-fijo}"
: "${PROYECTO:?Define PROYECTO=<id del proyecto GCP>}"
REGION="${REGION:-southamerica-west1}"          # Santiago
REGION_PROG="${REGION_PROG:-southamerica-east1}" # Cloud Scheduler no existe en Santiago; solo llama a la URL del panel
SERVICIO=fijo-panel
JOB=fijo-worker
SA="fijo-backend@${PROYECTO}.iam.gserviceaccount.com"
BUCKET="${PROYECTO}-fijo-rcv"
IMAGEN="${REGION}-docker.pkg.dev/${PROYECTO}/fijo/app:$(date +%Y%m%d-%H%M%S)"
gc() { gcloud --project "$PROYECTO" "$@"; }

echo "== APIs"
gc services enable run.googleapis.com firestore.googleapis.com secretmanager.googleapis.com \
  storage.googleapis.com cloudscheduler.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com

echo "== Recursos (se omiten si ya existen)"
gc firestore databases describe --database='(default)' >/dev/null 2>&1 || \
  gc firestore databases create --location="$REGION" --type=firestore-native
gc storage buckets describe "gs://$BUCKET" >/dev/null 2>&1 || \
  gc storage buckets create "gs://$BUCKET" --location="$REGION" --uniform-bucket-level-access --public-access-prevention
gc artifacts repositories describe fijo --location="$REGION" >/dev/null 2>&1 || \
  gc artifacts repositories create fijo --repository-format=docker --location="$REGION"
gc iam service-accounts describe "$SA" >/dev/null 2>&1 || \
  gc iam service-accounts create fijo-backend --display-name="Fijo backend (panel y corridas)"
# Una cuenta recién creada tarda unos segundos en estar disponible para asignarle permisos.
reintentar() { for i in 1 2 3 4 5 6; do "$@" && return 0; echo "  (reintento en 10 s)"; sleep 10; done; return 1; }
for ROL in roles/datastore.user roles/secretmanager.admin roles/run.developer roles/logging.logWriter; do
  reintentar gc projects add-iam-policy-binding "$PROYECTO" --member="serviceAccount:$SA" --role="$ROL" --condition=None >/dev/null
done
# Cloud Build usa la cuenta de cómputo por defecto; en proyectos nuevos ya no trae permisos.
NUM=$(gc projects describe "$PROYECTO" --format='value(projectNumber)')
reintentar gc projects add-iam-policy-binding "$PROYECTO" --member="serviceAccount:${NUM}-compute@developer.gserviceaccount.com" \
  --role=roles/cloudbuild.builds.builder --condition=None >/dev/null
gc storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$SA" --role=roles/storage.objectAdmin >/dev/null
gc iam service-accounts add-iam-policy-binding "$SA" --member="serviceAccount:$SA" --role=roles/iam.serviceAccountUser >/dev/null

echo "== Secretos de la aplicación (se crean una vez)"
for S in app-session-secret app-tick-token; do
  gc secrets describe "$S" >/dev/null 2>&1 || (openssl rand -hex 32 | gc secrets create "$S" --data-file=- --replication-policy=automatic)
done

echo "== Imagen"
gc builds submit --tag "$IMAGEN" .

ENV="MODO=gcp,GCP_PROJECT=$PROYECTO,GCP_REGION=$REGION,JOB_WORKER=$JOB,BUCKET=$BUCKET"
SECRETS="SESSION_SECRET=app-session-secret:latest,TICK_TOKEN=app-tick-token:latest"

echo "== Job de corridas"
gc run jobs deploy "$JOB" --image "$IMAGEN" --region "$REGION" --service-account "$SA" \
  --command python --args=-m,app.worker --set-env-vars "$ENV" --set-secrets "$SECRETS" \
  --tasks 1 --max-retries 0 --task-timeout 6h --memory 1Gi

echo "== Servicio (panel + API)"
gc run deploy "$SERVICIO" --image "$IMAGEN" --region "$REGION" --service-account "$SA" \
  --set-env-vars "$ENV" --set-secrets "$SECRETS" --allow-unauthenticated \
  --min-instances 0 --max-instances 2 --memory 512Mi
URL=$(gc run services describe "$SERVICIO" --region "$REGION" --format='value(status.url)')

echo "== Programador (cada hora: día 1, segunda pasada y programaciones)"
TOKEN=$(gc secrets versions access latest --secret app-tick-token)
if gc scheduler jobs describe fijo-tick --location "$REGION_PROG" >/dev/null 2>&1; then
  gc scheduler jobs update http fijo-tick --location "$REGION_PROG" --schedule "0 * * * *" --time-zone "America/Santiago" \
    --uri "$URL/api/internal/tick" --http-method POST --update-headers "X-Tick-Token=$TOKEN"
else
  gc scheduler jobs create http fijo-tick --location "$REGION_PROG" --schedule "0 * * * *" --time-zone "America/Santiago" \
    --uri "$URL/api/internal/tick" --http-method POST --headers "X-Tick-Token=$TOKEN"
fi

echo
echo "Listo: $URL"
echo "Primer usuario y cuenta de Laudus: ver deploy/README.md"
