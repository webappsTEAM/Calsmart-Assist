#!/bin/sh
set -e

# Migration coordination
#   RUN_MIGRATIONS=true  (default): apply migrations, then start the command.
#   RUN_MIGRATIONS=false: never migrate here; wait until another process (the
#     compose `migrate` service or an operator) has applied every migration, so
#     application processing never starts against an incomplete schema.
# A command that is itself `manage.py migrate` never waits.
case "$*" in
  *"manage.py migrate"*) ;;
  *)
    if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
      echo "[CALDIM Backend] Applying database migrations..."
      python manage.py migrate --noinput
    else
      attempts=0
      max_attempts="${MIGRATION_WAIT_ATTEMPTS:-150}"
      until python manage.py migrate --check >/dev/null 2>&1; do
        attempts=$((attempts + 1))
        if [ "$attempts" -ge "$max_attempts" ]; then
          echo "[CALDIM Backend] Migrations are still pending after waiting; refusing to start." >&2
          exit 1
        fi
        echo "[CALDIM Backend] Waiting for database migrations to be applied ($attempts/$max_attempts)..."
        sleep 2
      done
      echo "[CALDIM Backend] Database schema is current."
    fi
    ;;
esac

echo "[CALDIM Backend] Collecting static files..."
python manage.py collectstatic --noinput || true

echo "[CALDIM Backend] Starting application server..."
exec "$@"
