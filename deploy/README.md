# Despliegue en Google Cloud (proyecto de Fijo)

Arquitectura: una sola imagen.
- **Servicio Cloud Run `fijo-panel`**: el panel (React) y la API (`/api`), en la URL `*.run.app` que entrega Google. Al ser de uso interno, no lleva dominio propio. El acceso es con usuario y contraseña del panel.
- **Job Cloud Run `fijo-worker`**: ejecuta las corridas (SII → Laudus), un cliente a la vez. Lo lanza la API o el programador.
- **Cloud Scheduler `fijo-tick`**: llama cada hora a `/api/internal/tick`, que lanza la carga del día 1, la segunda pasada y las programaciones.
- **Firestore**: clientes, registros por mes, cargas, documentos creados (para la reversa), cuota, historial y bitácora.
- **Secret Manager**: claves del SII (`sii-<RUT>`), cuenta de Laudus (`laudus`), secreto de sesión y token del programador.
- **Cloud Storage** (`<proyecto>-fijo-rcv`, privado): CSV descargados del SII y subidos a mano.
- Región `southamerica-west1` (Santiago).

## Desplegar
```sh
gcloud auth login
PROYECTO=<id-del-proyecto> ./deploy/desplegar.sh
```
El mismo comando sirve para cada actualización.

## Crear el primer usuario y la cuenta de Laudus
Se hace desde un computador con acceso al proyecto, con las credenciales de aplicación:
```sh
gcloud auth application-default login
cd backend
MODO=gcp GCP_PROJECT=<id> python -m app.admin crear-usuario --usuario eduardo --nombre "Eduardo ..."
MODO=gcp GCP_PROJECT=<id> python -m app.admin laudus --usuario <usuario-laudus>   # o lo hace Eduardo desde el panel
```
Ambos comandos piden la contraseña por pantalla y no la guardan en ningún archivo.

## Costo esperado
- Cloud Run y Scheduler: casi cero (escala a 0).
- Secret Manager: unos USD 0,06 por clave al mes (120 clientes ≈ USD 7).
- Firestore y Storage: centavos.

Queda dentro del rango de USD 1–20 del acuerdo. Conviene configurar una alerta de presupuesto en USD 20 en la consola (Facturación → Presupuestos).
