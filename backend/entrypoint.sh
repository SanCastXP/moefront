#!/bin/sh
set -e

mkdir -p /app/data/media

echo "Running migrations..."
python manage.py migrate

echo "Seeding superuser..."
python manage.py seed_superuser

echo "Collecting static files..."
python manage.py collectstatic --noinput

echo "Starting gunicorn..."
exec gunicorn mf_backend.wsgi:application --bind 0.0.0.0:8000 --workers 3