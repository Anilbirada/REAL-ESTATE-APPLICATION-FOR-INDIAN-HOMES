#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
mkdir -p "$BACKUP_DIR"

echo "Starting PostgreSQL backup for INDIAN HOMES..."
docker compose exec -T postgres pg_dump -U "${POSTGRES_USER:-indian_homes}" "${POSTGRES_DB:-indian_homes}" | gzip > "${BACKUP_DIR}/indian_homes_${TIMESTAMP}.sql.gz"
echo "Backup saved to ${BACKUP_DIR}/indian_homes_${TIMESTAMP}.sql.gz"
