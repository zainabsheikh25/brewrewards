#!/usr/bin/env bash
# Daily encrypted PostgreSQL backup helper (Report Section 3 & Section 14)
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DB_URL="${DATABASE_URL:?Set DATABASE_URL to your PostgreSQL connection string}"
BACKUP_PASSPHRASE="${BACKUP_PASSPHRASE:?Set BACKUP_PASSPHRASE for AES-256 encryption}"

mkdir -p "$BACKUP_DIR"
OUT_FILE="${BACKUP_DIR}/brewrewards-${TIMESTAMP}.sql.gz.enc"

pg_dump "$DB_URL" | gzip | openssl enc -aes-256-cbc -pbkdf2 -salt -pass env:BACKUP_PASSPHRASE -out "$OUT_FILE"

# Retain last 14 days of encrypted backups
find "$BACKUP_DIR" -name "brewrewards-*.sql.gz.enc" -mtime +14 -delete

echo "Encrypted backup created: $OUT_FILE"
