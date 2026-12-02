#!/usr/bin/env bash
# Runs once, on the first start of an empty MySQL volume (docker-entrypoint-initdb.d).
# Creates the scratch schema the importer loads into before moving tables to the target.
set -euo pipefail
MYSQL_PWD="${MYSQL_ROOT_PASSWORD}" mysql --protocol=socket -uroot <<SQL
CREATE DATABASE IF NOT EXISTS olist_staging CHARACTER SET utf8mb4;
GRANT ALL PRIVILEGES ON olist_staging.* TO '${MYSQL_USER}'@'%';
FLUSH PRIVILEGES;
SQL
