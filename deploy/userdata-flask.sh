#!/bin/bash
# Boot script for each Flask instance. The launch template in
# deploy/cloudformation.yaml runs it once, as root, after exporting
# MYSQL_HOST, MYSQL_PORT, MYSQL_SECRET_ID and AWS_REGION.
# Output goes to /var/log/cloud-init-output.log.

# Stop on any error or missing variable.
set -euo pipefail

# Set this to your fork (keep the repository name tee-time-phase2).
REPO_URL="https://github.com/britan-hall/tee-time-phase2.git"
APP_DIR=/home/ec2-user/tee-time-phase2

# Install Python, git, and the mysql client (for loading seed data by hand).
yum install -y python3.12 git mariadb105

# Get the code and install it in a virtual environment.
git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR"
python3.12 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .

# App settings. No password: the app reads it from Secrets Manager.
# The app creates the tables itself. Never run schema.sql here (it drops them).
cat > .env <<EOF
MYSQL_HOST=$MYSQL_HOST
MYSQL_PORT=$MYSQL_PORT
MYSQL_DATABASE=tee_time
MYSQL_SECRET_ID=$MYSQL_SECRET_ID
AWS_DEFAULT_REGION=$AWS_REGION
EOF

# The app runs as ec2-user, so hand it the files, then start the service.
chown -R ec2-user:ec2-user "$APP_DIR"
cp deploy/tee-time.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now tee-time.service