#!/usr/bin/env bash
set -uo pipefail

# Restores a single Datadog dashboard from the latest S3 backup.
# Env vars:
#   DATADOG_API_KEY, DATADOG_APP_KEY  (required) Datadog credentials
#   DATADOG_SITE                 (optional) Datadog site, e.g. datadoghq.eu
#   DATADOG_BACKUP_BUCKET        (required) S3 bucket for backups
#   DATADOG_BACKUP_PREFIX        (optional) S3 key prefix, default: datadog-dashboard-backup
#   DASHBOARD_ID           (required) dashboard id to restore
#   (or pass the dashboard id as the first argument)

BUCKET="${DATADOG_BACKUP_BUCKET:?DATADOG_BACKUP_BUCKET environment variable is required}"
PREFIX="${DATADOG_BACKUP_PREFIX:-datadog-dashboard-backup}"
BASE="s3://${BUCKET}/${PREFIX}"

mkdir -p reports/existing_backup
find reports/existing_backup -name '*.json' -delete

if ! LATEST_KEY=$(aws s3 ls "${BASE}/" | sort | tail -n 1 | awk '{print $4}'); then
  echo "Failed to list s3://${BUCKET}/${PREFIX}/ - check AWS credentials" >&2
  exit 1
fi
if [[ -z "${LATEST_KEY}" ]]; then
  echo "No backups found under s3://${BUCKET}/${PREFIX}/" >&2
  exit 1
fi
echo "Latest backup in S3: ${PREFIX}/${LATEST_KEY}"
aws s3 cp "${BASE}/${LATEST_KEY}" reports/existing_backup/

echo "Executing restore script."
python3 dashboard_Restore.py "$@"
