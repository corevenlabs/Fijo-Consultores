# Backend Fijo — RCV (SII) → Laudus

FastAPI y el motor `rcv_laudus`. Sirve la API en `/api` y el panel React compilado en el mismo origen.

## Probar en local (Etapa A, con tus cuentas)
```powershell
cd backend
python -m venv .venv; .venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
$env:MODO="local"; $env:SESSION_SECRET="dev-local"; $env:TICK_TOKEN="dev-local"

# 1) Usuario del panel (pide la contraseña por pantalla)
.venv\Scripts\python -m app.admin crear-usuario --usuario orlando --nombre "Orlando M."

# 2) Panel compilado + API en http://localhost:8000
cd ..; npm run build; cd backend
.venv\Scripts\uvicorn app.main:app --port 8000
```
En el panel:
1. **Ajustes**: la cuenta de Laudus de pruebas.
2. **Clientes → Nuevo**: el RUT y la clave del SII de tu empresa o persona.
3. **Cargar mes**: con **Simular** se ve qué se cargaría sin escribir nada en Laudus.

Solo para probar el motor, sin el panel: `python -m rcv_laudus descargar|tipos|correr --simular` (ver `rcv_laudus`). Las claves se piden por pantalla.

En modo local, las claves quedan en `estado/secretos-dev.json`. Ese archivo está ignorado por git; bórralo al terminar las pruebas.

## Pruebas
`.venv\Scripts\python -m unittest discover -s tests -v`

## Pendiente de verificar con cuentas reales
- La descarga del SII (`sii_client.py`): usa endpoints no documentados del RCV. Si fallan, se cambia a Playwright.
- Los campos del DTO de Laudus (`mapper.py`): `fiscalPeriod`, VATDeduction y los ítems de venta.
- `config/tipos_documento.json`: llenarlo con la salida de `python -m rcv_laudus tipos`.

## Despliegue
Ver `../deploy/README.md`.
