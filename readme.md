# Datadog Dashboard Snapshot & Restore

Tools to **snapshot all Datadog dashboards** to JSON files in S3 and **restore
individual dashboards** from those snapshots.

## What it does

### Backup (snapshot)

1. Fetches every dashboard in the Datadog org via the API (parallel requests).
2. Writes a timestamped JSON file: `reports/current_backup/dashboard-backup-<ts>.json`.
3. Downloads the latest snapshot from S3 and deep-compares the two.
4. **Only uploads to S3 when something changed** — identical runs exit early,
   so the bucket accumulates one file per actual change.

### Restore

1. Downloads the latest snapshot from S3.
2. Finds the requested dashboard by ID.
3. Diffs it against the live dashboard in Datadog.
4. If identical → no-op. If different → `PUT` update. If missing in Datadog →
   `POST` create (prints the new dashboard ID).

### Deployment

Runs as a one-shot **Docker container on AWS ECS Fargate**, launched by an
Ansible playbook. Suitable for EventBridge Scheduler / cron triggering the
playbook.

## Repository layout

```
datadog/
├── dashboard_BackUp.py      # snapshot all dashboards, exit 0=same / 2=changed
├── dashboard_Restore.py     # restore one dashboard by ID
├── dashboard_backup.sh      # S3 download + backup wrapper (upload on change)
├── dashboard_restore.sh     # S3 download + restore wrapper
├── select_job.sh            # container entrypoint, dispatches on $ACTION
├── run_docker.sh            # local docker build & run helper
├── Dockerfile               # python:3.12-slim
├── requirements.txt
├── lib/                     # DatadogClient, DatadogUtils, backup_files, DateUtils
└── ansible/
    ├── dashboard_snapshot.yml          # playbook (hosts: localhost)
    ├── env_example/                    # inventory + group_vars template
    └── roles/dashboard_snapshot/       # ECS taskdef + run task
```

## Prerequisites

* Python 3.9+ (for local runs)
* AWS CLI configured with credentials that can read/write the snapshot bucket
* Datadog API + application keys with dashboard read (and write, for restore)
  scopes — see <https://docs.datadoghq.com/account_management/api-app-keys/>
* For Ansible deploys: `amazon.aws` + `community.aws` collections and `boto3`
  on the controller

## Configuration — environment variables

| Variable                | Required | Description                                   |
|-------------------------|----------|-----------------------------------------------|
| `DATADOG_API_KEY`       | yes      | Datadog API key                               |
| `DATADOG_APP_KEY`       | yes      | Datadog application key                       |
| `DATADOG_SITE`          | no       | Datadog site, e.g. `datadoghq.eu` (default `datadoghq.com`) |
| `DATADOG_BACKUP_BUCKET` | yes      | S3 bucket that stores snapshots              |
| `DATADOG_BACKUP_PREFIX` | no       | S3 key prefix (default `datadog-dashboard-backup`) |
| `ACTION`                | container| `backup` or `restore`                         |
| `DASHBOARD_ID`          | restore  | Dashboard ID to restore                       |

## How to run — Backup

### Locally

```bash
cd datadog
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export DATADOG_API_KEY=... DATADOG_APP_KEY=... \
       DATADOG_BACKUP_BUCKET=my-bucket
# optional: export DATADOG_SITE=datadoghq.eu
# optional: export DATADOG_BACKUP_PREFIX=my-prefix

ACTION=backup bash select_job.sh
# equivalent: bash dashboard_backup.sh
```

Output: writes `reports/current_backup/dashboard-backup-<timestamp>.json`,
compares against the latest S3 snapshot, uploads only if changed.

Exit codes: `0` = identical to latest snapshot (nothing uploaded),
`2` = changed (uploaded), anything else = failure.

### Via Docker

```bash
cd datadog
export DATADOG_API_KEY=... DATADOG_APP_KEY=... DATADOG_BACKUP_BUCKET=my-bucket
ACTION=backup ./run_docker.sh
```

Snapshots persist in `./reports/` on the host (mounted into the container).

### Via Ansible → ECS Fargate

```bash
cd datadog
# one-time: copy env_example to your environment and fill in group_vars/all.yml
cp -r ansible/env_example ansible/env_prod
$EDITOR ansible/env_prod/group_vars/all.yml

ansible-playbook -i ansible/env_prod ansible/dashboard_snapshot.yml \
  --extra-vars '{"action":"backup"}'
```

## How to run — Restore

Restore pushes a single dashboard **from the latest S3 snapshot back into
Datadog**: updates it if it exists and differs, creates it if it's missing,
does nothing if it already matches.

### Locally

```bash
cd datadog
export DATADOG_API_KEY=... DATADOG_APP_KEY=... \
       DATADOG_BACKUP_BUCKET=my-bucket

# by env var
DASHBOARD_ID=abc-def-123 ACTION=restore bash select_job.sh

# or by CLI argument
ACTION=restore bash dashboard_restore.sh abc-def-123
```

The script prints a diff of the dashboard before updating, plus a summary of
which dashboard IDs exist only in the snapshot or only in Datadog.

### Via Docker

```bash
cd datadog
export DATADOG_API_KEY=... DATADOG_APP_KEY=... DATADOG_BACKUP_BUCKET=my-bucket
DASHBOARD_ID=abc-def-123 ACTION=restore ./run_docker.sh
```

### Via Ansible → ECS Fargate

```bash
cd datadog
ansible-playbook -i ansible/env_prod ansible/dashboard_snapshot.yml \
  --extra-vars '{"action":"restore", "dashboard_id":"abc-def-123"}'
```

## Ansible deploy details

`ansible/dashboard_snapshot.yml` → role `dashboard_snapshot`:

1. Fetches Datadog credentials from AWS Secrets Manager
   (`credentials_secret`, expected JSON: `{"api_key":"...","app_key":"..."}`).
2. Optionally verifies the container image exists in ECR (`check_image`).
3. Registers/updates the ECS task definition (`taskdef_family`).
4. Runs the task on Fargate (`launch_type`) and waits for completion
   (`wait` + `wait_complete`).

All environment-specific values live in `ansible/env_*/group_vars/all.yml`:
account/region/cluster, subnets, security groups, IAM roles, ECR
repository/tag, CloudWatch log group, snapshot bucket/prefix, Datadog site.

Logs: CloudWatch log group configured via `log_group` (stream prefix
`dashboard_snapshot`).

## Notes & caveats

* Dashboard IDs differ between Datadog orgs — restoring into a *different* org
  creates new dashboards with new IDs.
* Snapshots store the full dashboard JSON exactly as returned by the Datadog
  API, including all widget definitions.
* `DATADOG_APP_KEY` needs `dashboards_read` for backup and
  `dashboards_write` for restore.
* The scheduled-job pattern: trigger `ansible-playbook ... '{"action":"backup"}'`
  from EventBridge Scheduler or any cron runner.
