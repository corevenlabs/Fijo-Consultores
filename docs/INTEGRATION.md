# Conectar el backend

## Estado de esta entrega

El dashboard está terminado como frontend de demostración. El login acepta un clic; las cargas, cuotas y programaciones son simulaciones persistidas en el navegador. Todavía no hay backend, autenticación real, conexión SII/Laudus, almacenamiento tributario ni ejecución de tareas.

La capa HTTP y los métodos de integración están implementados y probados en `src/services/apiClient.js` y `src/services/integrationService.js`. El contrato siguiente es una propuesta para construir el backend, no una descripción de endpoints existentes.

## Configuración pública

Copiar `.env.example` a `.env.local` y definir `REACT_APP_API_BASE_URL`. Ejemplos: `/api` si se sirve bajo el mismo dominio; `http://localhost:8080/api` durante desarrollo. Reiniciar el servidor después de cambiar variables. Estas variables quedan incluidas en el bundle público.

Nunca colocar contraseñas SII/Laudus ni claves de Google Cloud en `REACT_APP_*`. El backend debe recuperar las credenciales desde el gestor de secretos de la cuenta del cliente.

## Métodos preparados

| Área | Método y ruta propuesta | Resultado |
| --- | --- | --- |
| Sesión | `GET /auth/session` | Usuario autenticado y token CSRF si corresponde; `401` sin sesión |
| Inicio | `POST /auth/login` | Usuario y cookie de sesión; body `{ username, password }` |
| Salida | `POST /auth/logout` | `204`, invalida la cookie en el servidor |
| Resumen | `GET /dashboard?period=2026-11` | Snapshot del período descrito abajo |
| Clientes | `GET /clients?active=true&search=...&page=1` | `{ items, total, page, pageSize }` |
| Alta | `POST /clients` | Cliente creado; body `{ name, rut }` |
| Activación | `PATCH /clients/:id` | Cliente actualizado; body `{ active }` |
| Preparación | `POST /loads/preview` | Disponibilidad y cuota real por cliente; body `{ clientIds, period }` |
| Carga | `POST /loads` | `202` con `{ id, status }`; mismo body y header `Idempotency-Key` obligatorio |
| Progreso | `GET /loads/:id` | Trabajo, etapa, resultados por cliente y errores |
| Documentos | `GET /loads/:id/documents?page=1` | Documentos y resultado individual de la carga |
| Programación | `GET /schedules` | `{ items }` |
| Crear programación | `POST /schedules` | Programación creada; body `{ label, date, time, timeZone, clientIds, period }` |
| Pausar programación | `PATCH /schedules/:id` | Programación actualizada; body `{ enabled }` |
| Historial | `GET /history?period=2026-11&page=1` | `{ items, total, page, pageSize }` |

### Snapshot del dashboard

Conservar esta forma simplifica la adaptación del contexto actual. Importes en pesos chilenos enteros; fechas ISO 8601; períodos `YYYY-MM`; identificadores de tipo string.

```json
{
  "clients": [{ "id": "1", "name": "Cliente de ejemplo", "rut": "76.123.456-0", "initials": "CE", "color": "mint", "active": true }],
  "periods": {
    "2026-11": {
      "1": { "status": "pending", "documents": 128, "loaded": 0, "api": 180, "difference": 0 }
    }
  },
  "history": [],
  "schedules": []
}
```

Estados de registro: `pending`, `completed`, `review`, `blocked`. La desactivación es independiente del estado tributario: `active: false` mantiene todo el historial. El backend debe entregar registros explícitos para cada cliente/período solicitado: `emptyRecord()` actualmente inventa 48 documentos para la demo y debe retirarse en modo real.

### Previsualización de una carga

```json
{
  "period": "2026-11",
  "clients": [{
    "id": "1",
    "eligible": true,
    "found": 128,
    "alreadyLoaded": 100,
    "pending": 28,
    "quota": { "used": 180, "limit": 2000, "estimatedAdditional": 65 },
    "issues": []
  }]
}
```

Los números anteriores son ejemplos del formato. La estimación debe realizarla el backend con la estrategia de consultas real. El cálculo local de dos llamadas por documento es solo una simulación y no debe decidir cargas de producción.

### Progreso de un trabajo

```json
{
  "id": "job-1",
  "status": "running",
  "stage": "validation",
  "period": "2026-11",
  "clients": [{ "id": "1", "status": "running", "loaded": 12, "pending": 16 }],
  "issues": []
}
```

Estados de trabajo propuestos: `queued`, `running`, `completed`, `partial`, `failed`. Etapas: `download`, `validation`, `reconciliation`, `upload`. No marcar un trabajo como completado simplemente porque terminó una animación. Al finalizar, refrescar el snapshot y el historial desde el servidor.

### Errores

```json
{ "code": "PERIOD_BLOCKED", "message": "El período está cerrado en Laudus.", "errors": [] }
```

Códigos HTTP: `401` sesión vencida, `403` sin permiso, `409` RUT duplicado/conflicto de estado, `422` validación, `429` cuota/rate limit, `5xx` fallo de servicio. El cliente HTTP conserva status, code y errores de campo en `ApiError`; distingue cancelación, timeout y red. No reintenta automáticamente mutaciones.

## Conectar sin poner solicitudes en las vistas

1. **AuthContext**: sustituir `hasDemoSession()` por `auth.session()`, validar el formulario con `auth.signIn()` y usar `auth.signOut()`. Mantener el usuario real en el contexto. Mostrar errores de acceso. La transición del logo se debe coordinar con la respuesta real, sin conceder acceso por terminar la animación. Quitar el indicador `fijo-demo-session` como fuente de autorización.
2. **DashboardContext**: reemplazar la obtención del servicio demo por `dashboard.get(period)`. Hacer las mutaciones con `clients.create`, `clients.setActive`, `schedules.create` y `schedules.setEnabled`; actualizar el estado con sus respuestas o refrescar el snapshot. Retirar `localStorage` y los cálculos tributarios simulados. Manejar cargas iniciales, refetch por período y estados de mutación.
3. **Cargas**: consumir `loads.preview` antes de confirmar. Crear un trabajo con `loads.create` y una clave estable por intención de carga. Consultar su progreso con cancelación al desmontar; para grandes volúmenes puede usarse SSE. El backend ejecuta las llamadas a SII/Laudus. La deduplicación y el conteo de cuota deben ser transaccionales en el servidor.
4. **Formularios**: los manejadores actuales son síncronos por ser demo. Al conectar, esperar las promesas, mostrar errores y conservar valores antes de cerrar ventanas. El historial debe consultar páginas al servidor cuando supere el volumen actual.
5. **Programación**: enviar clientes, período y `America/Santiago` además de la fecha/hora; conectar el worker o scheduler. Actualmente solo guarda ejemplos y no ejecuta nada automáticamente.
6. **Credenciales**: el navegador envía cookies de sesión con `credentials: include`. Configurar cookies `HttpOnly`, `Secure` y la política `SameSite` apropiada. Si el API usa otro origen, restringir CORS al origen del frontend y habilitar credenciales. Configurar protección CSRF en mutaciones.

Se puede crear un cliente configurado para la sesión real:

```js
const client = createApiClient({
  getCsrfToken: () => session.csrfToken,
  onUnauthorized: () => clearSession(),
});
const services = createIntegrationService(client);
const controller = new AbortController();
const snapshot = await services.dashboard.get('2026-11', { signal: controller.signal });
// controller.abort() al desmontar o cambiar de período.
```

## Servicios externos pendientes

- Revisar e integrar el descargador RCV existente, sus formatos y estados del Registro/Pendientes/Reclamados.
- Validar los tipos de documentos que admite la API de Laudus y los impuestos específicos.
- Implementar verificación de períodos bloqueados, proveedores, duplicados y cuadratura por documento.
- Medir llamadas reales por RUT y mes; consultar las cuotas vigentes del contrato Laudus.
- Registrar los documentos creados por cada trabajo. La reversión requiere comprobar las operaciones admitidas por Laudus.
- Aprovisionar base de datos, gestor de secretos y ejecutor de trabajos en la cuenta de Google Cloud del cliente.
- Aplicar permisos por rol y organización y registrar acciones del usuario en el servidor.

## Ejecución y despliegue del frontend

Usar la versión de Node indicada en `.nvmrc` y ejecutar `npm ci`, `npm run test:ci` y `npm run build`. Servir la carpeta `build/` por HTTPS. La navegación usa hashes y no necesita reescritura de rutas. Configurar el reverse proxy de `/api` cuando se conecte el backend. Las variables de React se establecen antes de compilar.

El workflow de GitHub valida tests y build; no despliega ni conecta cuentas automáticamente. Las fotografías se sirven desde `public/images/login/` y sus fuentes están documentadas en `CREDITS.md`.
