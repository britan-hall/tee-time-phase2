# Deploy with CloudFormation (CLI)

This document explains how to launch the API with **AWS CloudFormation** and the **AWS CLI**. One stack creates a VPC, public and private subnets, a NAT gateway, a jump box, the security groups, the RDS database, the launch template, the load balancer, and the Auto Scaling group. Deleting the stack deletes them. The pages stay in the S3 bucket you create yourself. The template does not create that bucket.

The same stack and the page upload can be run from GitHub Actions. See [Deploy with GitHub Actions](deploy-github-actions.md).


## Prerequisites

You need the **AWS CLI** installed and configured with current AWS Academy Learner Lab credentials in the `[default]` profile. The commands below use region `us-east-1`.


## One-time setup

Each instance downloads its user-data script from GitHub, then clones that same repo. Both steps only work if the repo is a **public fork you own**, and `main` on that fork already contains your `REPO_URL`.

**Fork**

* On GitHub, open the class repository and choose **Fork**.
* Leave the repository name `tee-time-phase2`.
* The fork's address is `https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2`.

**Clone the fork**

From the directory where you keep projects:

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2.git
cd tee-time-phase2
git remote -v
```

`origin` must be your fork, not the class repository. If you already cloned the class repository, point `origin` at the fork and pull:

```bash
git remote set-url origin https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2.git
git remote -v
git pull origin main
```

**Set the repo the instances will clone**

The file `deploy/userdata-flask.sh` runs when a Flask instance boots. Near the top, `REPO_URL` is the repository the instance clones:

```
REPO_URL="https://github.com/britan-hall/tee-time-phase2.git"
```

That address is this fork. Another fork replaces `britan-hall` with its own GitHub username and leaves the repository name `tee-time-phase2` unchanged.

Commit the file and push it to `main` on your fork:

```bash
git add deploy/userdata-flask.sh
git commit -m "set github account"
git push origin main
```

If `git push` is rejected, `git remote -v` is still pointing at a repository you cannot write to. Set `origin` to your fork and push again.

The fork must stay public. A private fork cannot be downloaded by the instances.

The stack gives these resources fixed names: `tee-time-balancer-sg`, `tee-time-jump-sg`, `tee-time-instance-sg`, `tee-time-db-sg`, `tee-time-launch-template`, `tee-time-target-group`, `tee-time-load-balancer`, and `tee-time-auto-scaling`. If any of them already exist, delete them before you create the stack.

A stack that already uses the default VPC cannot be updated into this network. Delete that `tee-time` stack first. Deleting it deletes the RDS database and the data in it.


## Create the stack

`deploy/cloudformation.yaml` creates:

* VPC `tee-time-vpc` (`10.0.0.0/16`) with DNS hostnames enabled
* Public subnet `10.0.1.0/24` and public subnet `10.0.2.0/24` in two Availability Zones, routed to an internet gateway
* Private subnet `10.0.11.0/24` and private subnet `10.0.12.0/24` in those same two zones, routed to a NAT gateway in the first public subnet
* Jump box `tee-time-jump` in the first public subnet. It does not run the app
* Security group `tee-time-balancer-sg`, allowing HTTP from anywhere
* Security group `tee-time-jump-sg`, allowing SSH from anywhere
* Security group `tee-time-instance-sg`, allowing SSH only from `tee-time-jump-sg` and HTTP from `tee-time-balancer-sg`
* Security group `tee-time-db-sg`, allowing MySQL (port 3306) **only** from `tee-time-instance-sg`
* A Secrets Manager secret holding the database user (`tee_time`) and a generated password
* An RDS MySQL database (`db.t3.micro`, 20 GB) in the private subnets, whose user and password come from that secret. It is not reachable from the internet
* Launch template `tee-time-launch-template` (`t3.micro`, key `vockey`, `LabInstanceProfile`, no public IP). `deploy/userdata-flask.sh` installs the API and writes `.env` with the RDS hostname and the secret ARN (no password)
* Target group `tee-time-target-group`, health check path `/health`
* Application load balancer `tee-time-load-balancer` in the two public subnets, forwarding HTTP port 80 to the target group
* Auto Scaling group `tee-time-auto-scaling` in the two private subnets (minimum 1, desired 1, maximum 3) with a target tracking policy on average CPU utilization at 50

The database is Amazon RDS, not a process on an instance. The group launches Flask instances only after RDS is available. RDS creates the empty `tee_time` database. The app creates the tables when it starts. Private instances reach GitHub, the package repositories, and Secrets Manager through the NAT gateway.

**How the password gets to the app.** Nobody types or commits it. Secrets Manager generates it, and RDS reads it from the secret when the database is created. CloudFormation passes the RDS hostname and the secret's ARN to `deploy/userdata-flask.sh`, which writes them into `.env` (with no password). When the app starts, `ensure_settings()` in `src/tee_time/settings.py` sees `MYSQL_SECRET_ID` and loads the user and password from Secrets Manager with boto3. `LabInstanceProfile` on the launch template is what allows that read.

From the root of your fork, create the stack. The template creates the VPC and subnets. Replace `YOUR_GITHUB_USERNAME` with the same GitHub username you put in `REPO_URL`.

```bash
aws cloudformation create-stack \
  --region us-east-1 \
  --stack-name tee-time \
  --template-body file://deploy/cloudformation.yaml \
  --parameters \
    ParameterKey=GitHubUsername,ParameterValue=YOUR_GITHUB_USERNAME
```

Wait until the stack finishes creating. RDS takes about 5–10 minutes, and the Auto Scaling group launches Flask instances only after the database exists:

```bash
aws cloudformation wait stack-create-complete \
  --region us-east-1 \
  --stack-name tee-time
```


## After the stack is complete

Read the load balancer DNS name, the database endpoint, the secret ARN, and the jump box public IP from the stack outputs:

```bash
aws cloudformation describe-stacks \
  --region us-east-1 \
  --stack-name tee-time \
  --query 'Stacks[0].Outputs' \
  --output table
```

**CREATE_COMPLETE does not mean the app is ready.** User data still installs packages, clones the repo, and starts the API. The API creates the tables in RDS when it starts. Wait a few minutes, then:

```bash
curl -s http://LOAD_BALANCER_DNS_NAME/health
```

A 200 means a Flask instance can reach MySQL on RDS. If something failed, SSH through the jump box and check `/var/log/cloud-init-output.log`. Flask instances have no public IP. They are listed on the Auto Scaling group's **Instance management** tab. Copy the instance's private IPv4 address. `JumpBoxPublicIp` is the jump box.

```bash
ssh -i ~/.ssh/labsuser.pem -J ec2-user@JUMP_BOX_PUBLIC_IP ec2-user@FLASK_PRIVATE_IP
```

The private key stays on your laptop. `-J` uses it for the jump box and again for the Flask instance, so the key is not copied onto the jump box. The lab key is often named `labsuser.pem`. The instance login key pair is `vockey`. Direct SSH to a Flask instance is closed.

In `ui/config.js`, set `DEPLOY_URL` to `http://LOAD_BALANCER_DNS_NAME` with no port, then upload the pages as described in [Deploy the pages](deploy-s3.md).


## Load or reset sample data in RDS

The database starts with empty tables. To load `scripts/seed-data.sql`, SSH through the jump box to a Flask instance and run these commands. They read the password from Secrets Manager into `MYSQL_PWD`, which the `mysql` client uses without putting the password on the command line:

```bash
cd ~/tee-time-phase2
# Export the settings from .env (host, secret ARN, region) into this shell.
set -a; source .env; set +a
# Read the secret's JSON and keep only the password.
export MYSQL_PWD=$(aws secretsmanager get-secret-value --secret-id "$MYSQL_SECRET_ID" \
  --query SecretString --output text | python3 -c 'import json,sys; print(json.load(sys.stdin)["password"])')
mysql -h "$MYSQL_HOST" -u tee_time tee_time < scripts/seed-data.sql
```

To reset, apply `scripts/schema.sql` (drops and recreates the tables) before the seed file:

```bash
mysql -h "$MYSQL_HOST" -u tee_time tee_time < scripts/schema.sql
mysql -h "$MYSQL_HOST" -u tee_time tee_time < scripts/seed-data.sql
```

User data never runs `schema.sql`. Because every instance shares the same database, running it at boot would wipe the data each time a new instance starts.


## Delete the stack

Deleting the stack removes the Auto Scaling group and its instances, the load balancer, the target group, the launch template, the jump box, the RDS database **and all of its data**, the secret, the security groups, the NAT gateway, the Elastic IP, the routes, the subnets, and the VPC. Deleting RDS takes several minutes. It does not delete the website bucket.

**Console**

* Open **CloudFormation** in the same region where you created the stack.
* Select the stack named `tee-time`.
* Choose **Delete**.
* Confirm **Delete**.
* Wait until the stack disappears from the list, or until its status is `DELETE_COMPLETE`.

**Command line**

From any directory, with the same AWS credentials:

```bash
aws cloudformation delete-stack \
  --region us-east-1 \
  --stack-name tee-time

aws cloudformation wait stack-delete-complete \
  --region us-east-1 \
  --stack-name tee-time
```

The wait command finishes when the stack is gone. If delete fails, open the stack's **Events** tab in the console. The first event whose status is `DELETE_FAILED` names the resource that blocked it.