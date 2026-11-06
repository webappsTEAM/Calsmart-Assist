#!/bin/sh
set -e

echo "[CALDIM Backend] Applying database migrations..."
python manage.py migrate --noinput

echo "[CALDIM Backend] Collecting static files..."
python manage.py collectstatic --noinput || true

echo "[CALDIM Backend] Starting application server..."
exec "$@"

