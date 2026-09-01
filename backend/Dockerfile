# MoeFront backend image (mirrors the old monolith's proven Docker shape).
FROM python:3.11-slim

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

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN chmod +x entrypoint.sh \
    && mkdir -p /app/data/media /app/staticfiles

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]