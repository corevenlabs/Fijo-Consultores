# Fijo Consultores · Dashboard RCV

Interfaz React para administrar clientes y simular cargas del RCV a Laudus.

## Iniciar

```sh
nvm use
npm ci
npm start
```

Abrir http://localhost:3000.

```sh
npm run build
npm run test:ci
```

## Preparado para integrar

- Cliente HTTP compartido con cookies de sesión, soporte de CSRF, timeout, cancelación y errores estructurados.
- Métodos para autenticación, clientes, previsualización/carga, seguimiento de trabajos, programación e historial.
- `.env.example` con la URL pública del backend; `.gitignore` excluye configuraciones y credenciales locales.
- GitHub Actions ejecuta pruebas y compilación en cada push a `main` y en pull requests.
- [Guía de integración y contratos propuestos](docs/INTEGRATION.md).

Los métodos HTTP aún no sustituyen los servicios de demostración. El backend y las conexiones reales deben implementarse siguiendo la guía.

## Acceso de demostración

La primera pantalla es el inicio de sesión. Basta pulsar **Iniciar sesión**, sin completar usuario ni contraseña: el logo de Fijo se dibuja, se rellena y se desvanece antes de abrir el dashboard. El ciclo dura 2,5 segundos, no muestra botones y se suspende con la pestaña oculta. Con movimiento reducido muestra el logo completo sin animación y abre el dashboard después de una breve pausa. El acceso se conserva durante la sesión de la pestaña mediante un indicador en `sessionStorage`; **Cerrar sesión** lo elimina. No se almacenan ni validan las credenciales del formulario. Esto no es autenticación real ni protege información sensible.

La pantalla usa un fondo claro continuo en blanco y gris suave, con tres fotografías de equipos de consultoría integradas como hero con los títulos superpuestos, con transiciones suaves que alternan cada 6,5 segundos sin puntos de carrusel. No muestra botones de reproducción; la rotación se detiene al interactuar con el panel, ocultar la pestaña o activar la preferencia de movimiento reducido. El inicio ocupa el alto disponible de la pantalla: en móviles, el hero se presenta como una franja compacta debajo del formulario.

## Organización

- `src/views/`: resumen, clientes, programación e historial.
- `src/components/`: navegación, indicadores, tabla, seguimiento y ventanas de confirmación/detalle.
- `src/context/AuthContext.js`: acceso de demostración y cierre de sesión.
- `src/components/auth/`: marca, ilustraciones, rotación y transición de entrada.
- `src/hooks/useReducedMotion.js`: seguimiento de la preferencia de movimiento reducido.
- `src/context/DashboardContext.js`: carga inicial, período activo, indicadores derivados y acciones. Las vistas consumen `useDashboard()`; no importan datos ni servicios.
- `src/config/integrations.js`: URL y configuración pública del API.
- `src/services/apiClient.js`: transporte HTTP y errores.
- `src/services/integrationService.js`: métodos para el contrato propuesto del backend.
- `src/services/dashboardService.js`: adaptador de datos de demostración y persistencia local. Es el punto de sustitución para conectar el backend.
- `src/utils/format.js`: formatos chilenos y estados de carga.
- `src/index.css`: tokens visuales y estilos base.
- `src/App.css`: componentes, animaciones y adaptación a pantallas pequeñas.

## Funciones

Carga individual o múltiple con confirmación, progreso, búsqueda, filtros, paginación, períodos independientes, alta de clientes con validación de RUT, desactivación conservando historial, programación editable y exportación CSV. Navegación por hash compatible con atrás/adelante del navegador. Ventanas nativas con foco contenido y cierre con Escape. Las animaciones respetan la preferencia de movimiento reducido.

## Datos y conexión futura

Es una **demostración frontend**: no se conecta con SII, Laudus ni Google Cloud. Los datos ficticios y cambios se guardan en `localStorage`, bajo `fijo-demo-v1`. No ingresar credenciales ni datos tributarios reales. Para restaurar los ejemplos, eliminar esa entrada desde las herramientas del navegador.

El consumo de API se simula con dos llamadas por documento pendiente; no es una estimación validada con Laudus. Los documentos existentes se representan por un contador, sin conciliación documental real. Las diferencias y bloqueos de ejemplo detienen la carga; la reversión no está implementada.

Las programaciones se guardan localmente y se pueden pausar, pero no ejecutan tareas automáticas. Para producción se necesita un backend con autenticación/autorización, almacenamiento seguro, gestión de credenciales en Google Cloud, integración con la descarga existente, conciliación e idempotencia por documento, medición real de llamadas, manejo de errores y un ejecutor de tareas con zona horaria America/Santiago.

## Validación

Las pruebas cubren apertura de alertas, carga de clientes aptos, prevención de recargas, períodos bloqueados, aislamiento entre meses, conservación del historial y rechazo de RUT duplicados.
