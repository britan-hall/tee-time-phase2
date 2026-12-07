#!/bin/bash
# EC2 user-data script to install the API and its service.
# This script does not upload the pages. Those are files in ui/.
# The database is Amazon RDS, created by deploy/cloudformation.yaml.
#
# The CloudFormation template downloads this file and runs it once as root
# on first boot, after exporting these variables:
#   MYSQL_HOST       RDS endpoint hostname
#   MYSQL_PORT       RDS port (3306)
#   MYSQL_SECRET_ID  ARN of the Secrets Manager secret with user and password
#   AWS_REGION       region of the stack, so boto3 can find the secret
#
# All output is saved to /var/log/cloud-init-output.log.

# Exit on error, undefined variable, or failure in a pipeline.
# set -u also stops the script if a variable above was not exported.
set -euo pipefail

##############################################################################
##############################################################################
# CHANGE REPO_URL BELOW: REPLACE YOUR_GITHUB_USERNAME WITH YOUR GITHUB
# USERNAME. DO NOT CHANGE THE REPOSITORY NAME (tee-time-phase2).
##############################################################################
##############################################################################
REPO_URL="https://github.com/britan-hall/tee-time-phase2.git"

APP_DIR=/home/ec2-user/tee-time-phase2

# mariadb105 is only the mysql client (no server), for loading seed data by hand.
yum install -y python3.12 git mariadb105

git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR"

# Use python3.12 instead of python3 to ensure we use the correct version of Python
python3.12 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .

# Connection settings for the app. There is no password here: the app reads
# it from Secrets Manager (MYSQL_SECRET_ID) when it starts.
cat > .env <<EOF
MYSQL_HOST=$MYSQL_HOST
MYSQL_PORT=$MYSQL_PORT
MYSQL_DATABASE=tee_time
MYSQL_SECRET_ID=$MYSQL_SECRET_ID
AWS_DEFAULT_REGION=$AWS_REGION
EOF

# Tables: the app runs CREATE TABLE IF NOT EXISTS when it starts, so a new
# instance never drops data. Do not run scripts/schema.sql here; it drops
# the tables, and every new instance would wipe the shared database.

# This script runs as root, but the app runs as ec2-user. Change ownership
# to ec2-user for all files created in the previous steps.
chown -R ec2-user:ec2-user "$APP_DIR"

cp deploy/tee-time.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now tee-time.service