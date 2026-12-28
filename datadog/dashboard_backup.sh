#!/usr/bin/env bash
set -uo pipefail

# Backs up all Datadog dashboards to JSON and uploads to S3 only when changed.
# Env vars:
#   DATADOG_API_KEY, DATADOG_APP_KEY  (required) Datadog credentials
#   DATADOG_SITE                 (optional) Datadog site, e.g. datadoghq.eu
#   DATADOG_BACKUP_BUCKET        (required) S3 bucket for backups
#   DATADOG_BACKUP_PREFIX        (optional) S3 key prefix, default: datadog-dashboard-backup
#
# Exit codes from dashboard_BackUp.py:
#   0 = identical to latest backup (nothing uploaded)
#   2 = changed (uploaded to S3)
#   anything else = failure

BUCKET="${DATADOG_BACKUP_BUCKET:?DATADOG_BACKUP_BUCKET environment variable is required}"
PREFIX="${DATADOG_BACKUP_PREFIX:-datadog-dashboard-backup}"
BASE="s3://${BUCKET}/${PREFIX}"

mkdir -p reports/current_backup reports/existing_backup

# Only the snapshot produced by this run should be uploaded
find reports/current_backup -name '*.json' -delete
find reports/existing_backup -name '*.json' -delete

if ! LATEST_KEY=$(aws s3 ls "${BASE}/" | sort | tail -n 1 | awk '{print $4}'); then
  echo "Failed to list s3://${BUCKET}/${PREFIX}/ - check AWS credentials" >&2
  exit 1
fi
if [[ -n "${LATEST_KEY}" ]]; then
  echo "Latest backup in S3: ${PREFIX}/${LATEST_KEY}"
  aws s3 cp "${BASE}/${LATEST_KEY}" reports/existing_backup/
else
  echo "No existing backup found under s3://${BUCKET}/${PREFIX}/"
fi

echo "Executing backup script."
python3 dashboard_BackUp.py
EXIT_CODE=$?
echo "Backup script exit code: ${EXIT_CODE}"

case "${EXIT_CODE}" in
  0)
    echo "Backup is identical to the latest backup; nothing uploaded."
    ;;
  2)
    echo "Backup changed; uploading to ${BASE}/"
    aws s3 cp reports/current_backup/ "${BASE}/" --recursive
    ;;
  *)
    echo "Backup failed with exit code ${EXIT_CODE}" >&2
    exit "${EXIT_CODE}"
    ;;
esac
