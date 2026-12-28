# Datadog Dashboard Snapshot

Captures all Datadog dashboards to JSON files and stores them in an S3 bucket.
On each run the fresh snapshot is compared against the latest one in S3; a new
copy is only uploaded when something changed.

A restore script can also push a single dashboard from the latest snapshot back
into Datadog (updates it if it exists, creates it if it does not).

## Requirements

* Python 3.9+
* AWS CLI configured with credentials that can read/write the snapshot bucket
  (and, for the Ansible deploy, read the API secret and run ECS tasks)
* Environment variables `DATADOG_API_KEY` and `DATADOG_APP_KEY` must be set for
  all scripts. See
  [the docs](https://docs.datadoghq.com/account_management/api-app-keys/) for how
  to create them.
* Optional: `DATADOG_SITE` (e.g. `datadoghq.eu`, `us3.datadoghq.com`) if you are
  not on the default US1 site.

## Scripts

* `dashboard_BackUp.py` - fetches all dashboards and writes a timestamped JSON
  file under `reports/current_backup/`.
  Exit codes: `0` = identical to the latest snapshot, `2` = changed, other = error.
* `dashboard_Restore.py` - restores one dashboard from the latest snapshot.
  Pass the dashboard id as an argument or via `DASHBOARD_ID`.
* `dashboard_backup.sh` / `dashboard_restore.sh` - S3 download/upload wrappers
  used by the container entrypoint.
* `select_job.sh` - container entrypoint; dispatches on the `ACTION` env var
  (`backup` or `restore`).

## Environment variables

| Variable                 | Required | Description                                        |
|--------------------------|----------|----------------------------------------------------|
| `DATADOG_API_KEY`        | yes      | Datadog API key                                    |
| `DATADOG_APP_KEY`        | yes      | Datadog application key                            |
| `DATADOG_SITE`           | no       | Datadog site (default `datadoghq.com`)             |
| `DATADOG_BACKUP_BUCKET`  | yes      | S3 bucket receiving snapshots                      |
| `DATADOG_BACKUP_PREFIX`  | no       | S3 key prefix (default `datadog-dashboard-backup`) |
| `ACTION`                 | container| `backup` or `restore`                              |
| `DASHBOARD_ID`           | restore  | Dashboard id to restore                            |

## Local usage

```bash
pip install -r requirements.txt
export DATADOG_API_KEY=... DATADOG_APP_KEY=... DATADOG_BACKUP_BUCKET=my-bucket

ACTION=backup bash select_job.sh                          # or: bash dashboard_backup.sh
DASHBOARD_ID=abc-def ACTION=restore bash select_job.sh
```

## Docker

```bash
docker build -t datadog-dashboard-snapshot .
docker run --rm \
  -e DATADOG_API_KEY -e DATADOG_APP_KEY -e DATADOG_SITE \
  -e DATADOG_BACKUP_BUCKET -e DATADOG_BACKUP_PREFIX \
  -e ACTION -e DASHBOARD_ID \
  -v "$(pwd)"/reports:/app/reports \
  datadog-dashboard-snapshot
```

`run_docker.sh` automates the build/run for local use.

## Deploying the scheduled job on AWS ECS (Ansible)

The playbook in `ansible/` builds an ECS task definition and runs it once on
Fargate. Prerequisites on the controller:

```bash
ansible-galaxy collection install amazon.aws
pip install boto3          # required by the amazon.aws.aws_secret lookup
```

1. Copy `ansible/env_example/` to a directory for your environment and fill in
   `group_vars/all.yml` with your account id, cluster, subnets, security
   groups, IAM roles, ECR repo/tag, log group, snapshot bucket, and the name of
   the Secrets Manager secret holding `{"api_key": "...", "app_key": "..."}`.
2. Push the image to ECR (see the Docker section; tag it with `image_tag`).
3. Run:

```bash
# Backup
ansible-playbook -i ansible/env_example ansible/dashboard_snapshot.yml \
  --extra-vars '{"action":"backup"}'

# Restore a specific dashboard
ansible-playbook -i ansible/env_example ansible/dashboard_snapshot.yml \
  --extra-vars '{"action":"restore", "dashboard_id":"<dashboard-id>"}'
```

Task logs are written to the configured CloudWatch log group.
