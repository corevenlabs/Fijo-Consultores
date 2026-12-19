# Una sola imagen para el servicio (API + panel) y para el job de corridas.
FROM node:22-alpine AS front
WORKDIR /front
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY public ./public
COPY src ./src
ENV REACT_APP_API_BASE_URL=/api
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MODO=gcp FRONT_BUILD=/app/build
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY --from=front /front/build /app/build
RUN useradd -m app && rm -rf .venv estado tests
USER app
# Servicio:  uvicorn (por defecto).  Job:  python -m app.worker --carga <id>
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers"]
