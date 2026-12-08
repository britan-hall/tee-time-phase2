#!/bin/bash
# EC2 user-data script for the database instance. Installs MariaDB, creates
# the tee_time database and account, and loads the schema.
#
# When you launch the instance, paste this file into the User data field.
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
REPO_URL="https://github.com/GITHUB_USERNAME/tee-time-phase2.git"

APP_DIR=/home/ec2-user/tee-time-phase2

yum install -y git mariadb105-server

git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR"

# Listen on the private network so the Flask instances can connect.
cat > /etc/my.cnf.d/tee-time.cnf <<'EOF'
[mysqld]
bind-address=0.0.0.0
EOF

systemctl enable --now mariadb

# The Flask instances connect from other hosts, so the account is
# 'tee_time'@'%' instead of the localhost accounts in scripts/create-db.sql.
# tee-time-db-sg only lets the Flask instances reach port 3306.
mysql -u root <<'EOF'
CREATE DATABASE IF NOT EXISTS tee_time;
CREATE USER IF NOT EXISTS 'tee_time'@'%' IDENTIFIED BY 'tee_time';
GRANT ALL PRIVILEGES ON tee_time.* TO 'tee_time'@'%';
FLUSH PRIVILEGES;
EOF

# Only here: schema.sql drops every table, and this instance boots once.
mysql -u root tee_time < scripts/schema.sql

chown -R ec2-user:ec2-user "$APP_DIR"
