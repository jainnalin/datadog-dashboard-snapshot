#!/usr/bin/env bash
set -Eeuo pipefail
set -x

# Rebuilds the image and runs it, passing through all relevant env vars
# and mounting ./reports so snapshot files persist on the host.
IMAGE_NAME="${IMAGE_NAME:-datadog-dashboard-snapshot}"
CONTAINER_NAME="dashboard-snapshot-$$"

docker build -t "${IMAGE_NAME}" .

if docker ps -a --format '{{.Names}}' | grep -qx "${CONTAINER_NAME}"; then
  docker rm -f "${CONTAINER_NAME}" >/dev/null
fi

docker run --rm \
  --name "${CONTAINER_NAME}" \
  -e DATADOG_API_KEY \
  -e DATADOG_APP_KEY \
  -e DATADOG_SITE \
  -e DATADOG_BACKUP_BUCKET \
  -e DATADOG_BACKUP_PREFIX \
  -e ACTION \
  -e DASHBOARD_ID \
  -v "$(pwd)"/reports:/app/reports \
  "${IMAGE_NAME}" \
  "$@"
