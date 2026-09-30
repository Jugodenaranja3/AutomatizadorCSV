# --------------------------------------------------
# Stage 1: construir frontend React/Vite
# --------------------------------------------------

FROM node:22-alpine AS frontend-builder

WORKDIR /app/web

COPY web/package.json ./
COPY web/package-lock.json ./

RUN npm ci

COPY web/ ./

RUN npm run build


# --------------------------------------------------
# Stage 2: runtime Python/FastAPI
# --------------------------------------------------

FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
COPY pyproject.toml ./
COPY src ./src

RUN python -m pip install \
    --no-cache-dir \
    --upgrade pip \
    && python -m pip install \
    --no-cache-dir \
    -r requirements.txt \
    && python -m pip install \
    --no-cache-dir \
    --no-deps \
    .

COPY --from=frontend-builder \
    /app/web/dist \
    ./web/dist

RUN mkdir -p /app/output/web

EXPOSE 8000

CMD ["sh", "-c", "exec uvicorn automatizador_csv.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]