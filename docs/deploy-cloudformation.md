# Deploy with CloudFormation (CLI)

This document explains how to launch the API with **AWS CloudFormation** and the **AWS CLI**. One stack creates the security groups, the database instance, the launch template, the load balancer, and the Auto Scaling group. Deleting the stack deletes them. The pages stay in the S3 bucket you create yourself. The template does not create that bucket.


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

The files `deploy/userdata-db.sh` and `deploy/userdata-flask.sh` are used when an instance boots. You must change `REPO_URL` in **both** before you deploy. Near the top of each is:

```
REPO_URL="https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2.git"
```

Replace `YOUR_GITHUB_USERNAME` with your GitHub username. Do not change the repository name `tee-time-phase2`.

Commit both files and push them to `main` on your fork:

```bash
git add deploy/userdata-db.sh deploy/userdata-flask.sh
git commit -m "set github account"
git push origin main
```

If `git push` is rejected, `git remote -v` is still pointing at a repository you cannot write to. Set `origin` to your fork and push again.

The fork must stay public. A private fork cannot be downloaded by the instances.

The stack gives these resources fixed names: `tee-time-balancer-sg`, `tee-time-instance-sg`, `tee-time-db-sg`, `tee-time-launch-template`, `tee-time-target-group`, `tee-time-load-balancer`, and `tee-time-auto-scaling`. If any of them already exist, delete them before you create the stack.


## Create the stack

`deploy/cloudformation.yaml` creates:

* Security group `tee-time-balancer-sg`, allowing HTTP from anywhere
* Security group `tee-time-instance-sg`, allowing SSH from anywhere and HTTP from `tee-time-balancer-sg`
* Security group `tee-time-db-sg`, allowing SSH from anywhere and MySQL (port 3306) from `tee-time-instance-sg`
* Database instance `tee-time-db` in `us-east-1a`, tagged `tee-time-role=db`. `deploy/userdata-db.sh` installs MariaDB, creates the `tee_time` database and account, and loads `scripts/schema.sql`
* Launch template `tee-time-launch-template` (`t3.micro`, key `vockey`, `LabInstanceProfile`). `deploy/userdata-flask.sh` installs the API, and `scripts/write_dotenv.py` finds the database instance by its tag and writes `.env`
* Target group `tee-time-target-group`, health check path `/health`
* Application load balancer `tee-time-load-balancer` in subnets `us-east-1a` and `us-east-1b`, forwarding HTTP port 80 to the target group
* Auto Scaling group `tee-time-auto-scaling` (minimum 1, desired 1, maximum 3) with a target tracking policy on average CPU utilization at 50

MySQL is installed on the database instance by its user-data script. It is not a separate AWS database. The group launches Flask instances after the database instance is running, and each one waits for MySQL before it starts Gunicorn.

From the root of your fork, look up the default VPC and the default subnet in each Availability Zone, then create the stack. Replace `YOUR_GITHUB_USERNAME` with the same GitHub username you put in `REPO_URL`.

```bash
VPC_ID=$(aws ec2 describe-vpcs \
  --region us-east-1 \
  --filters Name=is-default,Values=true \
  --query 'Vpcs[0].VpcId' \
  --output text)

SUBNET_A=$(aws ec2 describe-subnets \
  --region us-east-1 \
  --filters Name=default-for-az,Values=true Name=availability-zone,Values=us-east-1a \
  --query 'Subnets[0].SubnetId' \
  --output text)

SUBNET_B=$(aws ec2 describe-subnets \
  --region us-east-1 \
  --filters Name=default-for-az,Values=true Name=availability-zone,Values=us-east-1b \
  --query 'Subnets[0].SubnetId' \
  --output text)

aws cloudformation create-stack \
  --region us-east-1 \
  --stack-name tee-time \
  --template-body file://deploy/cloudformation.yaml \
  --parameters \
    ParameterKey=GitHubUsername,ParameterValue=YOUR_GITHUB_USERNAME \
    ParameterKey=VpcId,ParameterValue="$VPC_ID" \
    ParameterKey=SubnetIdA,ParameterValue="$SUBNET_A" \
    ParameterKey=SubnetIdB,ParameterValue="$SUBNET_B"
```

Wait until the stack finishes creating:

```bash
aws cloudformation wait stack-create-complete \
  --region us-east-1 \
  --stack-name tee-time
```


## After the stack is complete

Read the load balancer DNS name from the stack output:

```bash
aws cloudformation describe-stacks \
  --region us-east-1 \
  --stack-name tee-time \
  --query 'Stacks[0].Outputs' \
  --output table
```

**CREATE_COMPLETE does not mean the app is ready.** User data still installs packages, clones the repo, starts MySQL, and starts the API. Wait a few minutes, then:

```bash
curl -s http://LOAD_BALANCER_DNS_NAME/health
```

A 200 means a Flask instance can reach MySQL on the database instance. If something failed, SSH to an instance's public IPv4 address and check `/var/log/cloud-init-output.log`. Flask instances are listed on the Auto Scaling group's **Instance management** tab. The database instance is named `tee-time-db`.

```bash
ssh -i ~/.ssh/labsuser.pem ec2-user@PUBLIC_IP
```

The lab key is often named `labsuser.pem`. The instance login key pair is `vockey`.

In `ui/config.js`, set `DEPLOY_URL` to `http://LOAD_BALANCER_DNS_NAME` with no port, then upload the pages as described in [Deploy the pages](deploy-s3.md).


## Delete the stack

Deleting the stack removes the Auto Scaling group and its instances, the load balancer, the target group, the launch template, the database instance, and all three security groups. The members and bookings stored on the database instance are deleted with it. It does not delete the website bucket.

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
