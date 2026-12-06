#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${DATABASE_URL:-}" ]]; then
  echo "ERROR: Set DATABASE_URL (libpq/psql format, e.g. postgresql://user:pass@host:5432/db)" >&2
  exit 1
fi

MIGRATION_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/migrations" && pwd)"

echo "Applying Mess Rescue SQL migrations in order from $MIGRATION_DIR..."
for file in "$MIGRATION_DIR"/*.sql; do
  echo " -> Applying $(basename "$file")"
  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$file"
done

echo "All migrations applied successfully."
