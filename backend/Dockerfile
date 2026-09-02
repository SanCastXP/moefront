# MoeFront single-container image: builds the Astro SSG frontend (baked dist)
# and serves it together with the Django REST API from one gunicorn.
# Build context is the repo ROOT (see docker-compose.yml: context: ..).
#
# Stage 1 — build the Astro frontend (PUBLIC_* vars are inlined by Vite at
# build time; PUBLIC_API_URL='' keeps the API same-origin).
FROM node:22-alpine AS frontend
WORKDIR /frontend
ARG PUBLIC_API_URL=''
ARG PUBLIC_TURNSTILE_SITE_KEY=''
ENV PUBLIC_API_URL=$PUBLIC_API_URL PUBLIC_TURNSTILE_SITE_KEY=$PUBLIC_TURNSTILE_SITE_KEY
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build   # → /frontend/dist

# Stage 2 — Django backend + baked frontend dist. Django 6.1 requires Python >= 3.12.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Pillow build deps + curl for the compose healthcheck.
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        libjpeg62-turbo-dev \
        zlib1g-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .
# Bake the built dist BEFORE gunicorn starts: WhiteNoise builds its file map
# once at startup from WHITENOISE_ROOT, so the dist must already be present.
COPY --from=frontend /frontend/dist /app/frontend_dist

RUN chmod +x entrypoint.sh \
    && mkdir -p /app/data/media /app/staticfiles

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]