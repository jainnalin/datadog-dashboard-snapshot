#!/usr/bin/env bash
set -euo pipefail

# Selects backup or restore based on the ACTION env var.

case "${ACTION:-}" in
  backup)
    echo "Run dashboard snapshot (backup) process"
    bash ./dashboard_backup.sh "$@"
    ;;
  restore)
    echo "Run dashboard restore process"
    bash ./dashboard_restore.sh "$@"
    ;;
  *)
    echo "Unknown ACTION '${ACTION:-}'; expected 'backup' or 'restore'" >&2
    exit 2
    ;;
esac
