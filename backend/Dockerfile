# Meal Planner - multi-stage image. Build kontext: koren projektu (context: .)

# Stage 1: build frontendu
FROM node:22-alpine AS frontend-build
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: backend + hotovy frontend
FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    DATA_DIR=/app/data \
    XML_DATA_DIR=/app/data/xml \
    DATABASE_URL=sqlite:////app/data/meal_planner.db

# Rozlozenie /app/backend a /app/frontend/dist zodpoveda PROJECT_ROOT v backend/app/core/config.py
WORKDIR /app/backend
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ /app/backend/
COPY --from=frontend-build /build/frontend/dist /app/frontend/dist
# Prazdna kostra XML dat (bez tajomstiev); pri pripojenom volume sa dopln zo seed obsahu
COPY data/ /app/data-seed/

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app
USER appuser

VOLUME ["/app/data"]
EXPOSE 8000

# Shell forma kvoli expanzii ${PORT}; migracie, potom uvicorn na 0.0.0.0
CMD ["sh", "-c", "cp -rn /app/data-seed/. /app/data/ 2>/dev/null; alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
