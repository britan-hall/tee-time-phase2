#!/bin/bash
# EC2 user-data script to install the API, MySQL, and the service.
# This script does not upload the pages. Those are files in ui/.
#
# When you launch an instance, paste this file into the User data field.
# Cloud-init runs it once as root on first boot.
#
# All output is saved to /var/log/cloud-init-output.log.

# Exit on error, undefined variable, or failure in a pipeline.
set -euo pipefail

##############################################################################
##############################################################################
# CHANGE REPO_URL BELOW: REPLACE YOUR_GITHUB_USERNAME WITH YOUR GITHUB
# USERNAME. DO NOT CHANGE THE REPOSITORY NAME (tee-time-phase2).
##############################################################################
##############################################################################
REPO_URL="https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2.git"

APP_DIR=/home/ec2-user/tee-time-phase2

yum install -y python3.12 git mariadb105-server

git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR"

# Use python3.12 instead of python3 to ensure we use the correct version of Python
python3.12 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .

cat > .env <<'EOF'
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=tee_time
MYSQL_PASSWORD=tee_time
MYSQL_DATABASE=tee_time
EOF

systemctl enable --now mariadb

mysql -u root <<'EOF'
CREATE DATABASE IF NOT EXISTS tee_time;
CREATE USER IF NOT EXISTS 'tee_time'@'localhost' IDENTIFIED BY 'tee_time';
CREATE USER IF NOT EXISTS 'tee_time'@'127.0.0.1' IDENTIFIED BY 'tee_time';
GRANT ALL PRIVILEGES ON tee_time.* TO 'tee_time'@'localhost';
GRANT ALL PRIVILEGES ON tee_time.* TO 'tee_time'@'127.0.0.1';
FLUSH PRIVILEGES;
EOF

mysql -u tee_time -ptee_time tee_time < scripts/schema.sql

# This script runs as root, but the app runs as ec2-user. Change ownership
# to ec2-user for all files created in the previous steps.
chown -R ec2-user:ec2-user "$APP_DIR"

cp deploy/tee-time.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now tee-time.service
