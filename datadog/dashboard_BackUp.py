import json
import os
import sys
from time import time

from deepdiff import DeepDiff

from lib.DatadogUtils import get_raw_dashboards
from lib.DateUtils import get_date_and_time_string
from lib.backup_files import load_latest_json

EXIT_NO_CHANGE = 0
EXIT_CHANGED = 2
CURRENT_DIR = "reports/current_backup"
EXISTING_DIR = "reports/existing_backup"


def main():
    api_key = os.getenv("DATADOG_API_KEY")
    app_key = os.getenv("DATADOG_APP_KEY")
    site = os.getenv("DATADOG_SITE")
    if not api_key or not app_key:
        print("DATADOG_API_KEY and DATADOG_APP_KEY environment variables are required")
        return 1

    os.makedirs(CURRENT_DIR, exist_ok=True)
    os.makedirs(EXISTING_DIR, exist_ok=True)

    ts = time()
    print("Pulling dashboard info, this may take a minute...")
    all_dashboards = get_raw_dashboards(api_key, app_key, site)
    if not all_dashboards:
        print("No dashboards returned from Datadog; aborting backup")
        return 1

    datename = get_date_and_time_string()
    current_file = os.path.join(CURRENT_DIR, f"dashboard-backup-{datename}.json")
    with open(current_file, "w") as outfile:
        json.dump(all_dashboards, outfile, indent=2)
    print(f"Wrote {len(all_dashboards)} dashboards to {current_file} in {time() - ts:.1f}s")

    existing = load_latest_json(EXISTING_DIR)
    if existing is None:
        print("No existing backup found; treating backup as changed")
        return EXIT_CHANGED

    diff = DeepDiff(existing, all_dashboards, ignore_order=True)
    if not diff:
        print("No difference from existing backup")
        return EXIT_NO_CHANGE

    print("Dashboard backup differs from existing backup")
    return EXIT_CHANGED


if __name__ == "__main__":
    sys.exit(main())
