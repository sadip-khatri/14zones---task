#!/bin/sh
# Container start-up: apply migrations, make sure the admin exists (and demo data if enabled), run the API.
set -e

echo "Running database migrations..."
alembic upgrade head

echo "Seeding..."
python -m app.scripts.seed

echo "Starting API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
