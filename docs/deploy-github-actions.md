# Deploy with GitHub Actions

`.github/workflows/deploy.yml` creates or updates the `tee-time` stack and publishes `ui/` to the website bucket. You start it by hand. It does not run on every push.

Learner Lab credentials are an access key, a secret key, and a session token, and they expire when the lab session ends. The lab does not let you create a long-lived role for GitHub to assume. Paste fresh credentials into the repository secrets each time you start a lab, then run the workflow.


## Before the first run

The workflow file has to be on the default branch of your fork, `main`. Until it is, the **Run workflow** button does not appear. The fork stays public, and `REPO_URL` in `deploy/userdata-flask.sh` already points at that fork, as described in [Deploy with CloudFormation](deploy-cloudformation.md).

Create the website bucket once, with public reads and static website hosting, as described in [Deploy the pages](deploy-s3.md). The workflow does not create the bucket. The stack does not either.

On your fork, open **Settings**, **Secrets and variables**, **Actions**.

**Secrets.** Copy them from the current Learner Lab AWS details. Replace all three when you start a new lab session. A key and secret without the session token are rejected.

| Secret | Lab field |
|---|---|
| `AWS_ACCESS_KEY_ID` | `aws_access_key_id` |
| `AWS_SECRET_ACCESS_KEY` | `aws_secret_access_key` |
| `AWS_SESSION_TOKEN` | `aws_session_token` |

**Variables.** These do not expire.

| Variable | Value |
|---|---|
| `GH_USERNAME` | Your GitHub username. The stack downloads `deploy/userdata-flask.sh` from this account. |
| `WEBSITE_BUCKET` | The bucket name only, such as `tee-time-<username>`. Leave off `s3://`. |


## Run it

Open the **Actions** tab on the fork, choose **Deploy**, and choose **Run workflow**. The job is allowed 40 minutes. Creating the database takes about 5–10 minutes the first time.

The run does four things:

1. Runs `aws cloudformation deploy` on `deploy/cloudformation.yaml` for the stack named `tee-time`. The template creates the VPC, the public and private subnets, and the jump box. That creates the stack when it is missing and updates it when it is already there. It does not delete the stack first. Deleting the stack would delete the RDS database and the data in it. A stack that still uses the default VPC cannot be updated into this network, so delete that stack before the first deploy of this template.
2. Reads `LoadBalancerDNSName` from the stack outputs.
3. On the runner only, writes `ui/config.js` so `DEPLOY_URL` is `http://` plus that DNS name, then syncs `ui/` to `WEBSITE_BUCKET`. The copy of `ui/config.js` in git stays `http://YOUR_DNS_NAME`.
4. Polls `http://<load-balancer>/health` for about six minutes.

When the run is green, open the bucket website endpoint:

```text
http://WEBSITE_BUCKET.s3-website-us-east-1.amazonaws.com
```

Use that address. An object link from the S3 console is HTTPS, and the browser then blocks the page's call to the HTTP API. The page prints **Failed to fetch** and stays that way until you reload. The same message appears if you open the site while the new instance is still returning 502. The log shows those 502s, then `{"status":"ok"}`. Reload after the run finishes.

The slots on a new stack are empty. The workflow does not load `scripts/seed-data.sql`. Seed the database from a Flask instance, as described in [Deploy with CloudFormation](deploy-cloudformation.md).


## What a later run does not replace

Updating the stack does not put new Python on the instances that are already running. User data in `deploy/userdata-flask.sh` runs once, on first boot, and clones `main`. A template change creates a new launch-template version. The Auto Scaling group keeps the current instance until you start an instance refresh:

```bash
aws autoscaling start-instance-refresh \
  --region us-east-1 \
  --auto-scaling-group-name tee-time-auto-scaling
```

A refresh is safe for this app. The tables are created with `CREATE TABLE IF NOT EXISTS`, and user data does not run `scripts/schema.sql`.

The template gives resources fixed names (`tee-time-load-balancer`, `tee-time-db-sg`, and the rest). If one of those names already exists and it is not part of the `tee-time` stack, the update fails until that leftover is removed.


## Pull request checks

Three other workflows run on a pull request and on a push to `main`. They do not use AWS credentials and they do not deploy.

| Workflow | What it runs |
|---|---|
| Test | `ruff check src`, then `pytest` against a MySQL 8 service and the `tee_time_test` database |
| CloudFormation | `cfn-lint deploy/cloudformation.yaml` |
| Workflows | `actionlint` on the files in `.github/workflows/` |

Open **Actions** on the repository and choose the workflow name to see its runs. On a pull request, each workflow is its own check.
