import os
import sys

import requests
from deepdiff import DeepDiff

from lib.DatadogClient import DatadogClient
from lib.backup_files import load_latest_json

EXISTING_DIR = "reports/existing_backup"


def get_dashboard_id():
    dashboard_id = (
        os.getenv("DASHBOARD_ID")
        or (sys.argv[1] if len(sys.argv) > 1 else None)
    )
    return str(dashboard_id).strip() if dashboard_id else None


def fetch_current_dashboard(client, dashboard_id):
    try:
        return client.get_dashboard(dashboard_id).json()
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            return None
        raise


def main():
    api_key = os.getenv("DATADOG_API_KEY")
    app_key = os.getenv("DATADOG_APP_KEY")
    site = os.getenv("DATADOG_SITE")
    if not api_key or not app_key:
        print("DATADOG_API_KEY and DATADOG_APP_KEY environment variables are required")
        return 1

    dashboard_id = get_dashboard_id()
    if not dashboard_id:
        print("Usage: dashboard_Restore.py <dashboard_id> (or set DASHBOARD_ID env var)")
        return 1
    print(f"Restoring dashboard id: {dashboard_id}")

    os.makedirs(EXISTING_DIR, exist_ok=True)

    backup = load_latest_json(EXISTING_DIR)
    if backup is None:
        print("No existing backup found in reports/existing_backup/")
        return 1

    backup_dashboard = next(
        (d for d in backup if str(d.get("id")) == dashboard_id), None
    )
    if backup_dashboard is None:
        backup_ids = [str(d.get("id")) for d in backup]
        print(f"Dashboard {dashboard_id} not found in backup. Available ids: {backup_ids}")
        return 1

    client = DatadogClient(api_key, app_key, site)

    # Report which dashboards exist only in the backup or only in Datadog
    live_ids = {str(d["id"]) for d in client.get_dashboard_list().json()["dashboards"]}
    backup_ids = {str(d.get("id")) for d in backup}
    added = sorted(live_ids - backup_ids)
    removed = sorted(backup_ids - live_ids)
    if added:
        print(f"Dashboards in Datadog but not in backup: {added}")
    if removed:
        print(f"Dashboards in backup but not in Datadog: {removed}")

    current = fetch_current_dashboard(client, dashboard_id)

    if current is None:
        payload = DatadogClient.dashboard_payload(backup_dashboard)
        response = client.create_dashboard(payload)
        new_id = response.json().get("id")
        print(f"Dashboard {dashboard_id} does not exist in Datadog; created new dashboard id {new_id}")
        return 0

    current_payload = DatadogClient.dashboard_payload(current)
    backup_payload = DatadogClient.dashboard_payload(backup_dashboard)
    diff = DeepDiff(current_payload, backup_payload, ignore_order=True)
    if not diff:
        print(f"Dashboard {dashboard_id} already matches the backup; nothing to do")
        return 0

    print(f"Dashboard {dashboard_id} differs from backup:")
    print(diff)

    client.update_dashboard(dashboard_id, backup_payload)
    print(f"Updated dashboard {dashboard_id} from backup")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except requests.RequestException as e:
        print(f"Datadog API request failed: {e}")
        sys.exit(1)
