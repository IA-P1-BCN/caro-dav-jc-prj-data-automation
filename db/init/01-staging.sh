#!/usr/bin/env bash
# Runs once, on the first start of an empty MySQL volume (docker-entrypoint-initdb.d).
# Creates the scratch schema the importer loads into before moving tables to the target.
#
# The entrypoint executes this file if it is executable and SOURCES it otherwise
# (e.g. a checkout that lost the exec bit), so it must not change shell options
# such as `set -u`: they would leak into the entrypoint. Errors still stop the
# init because the entrypoint runs with `set -e`.
MYSQL_PWD="${MYSQL_ROOT_PASSWORD}" mysql --protocol=socket -uroot <<SQL
CREATE DATABASE IF NOT EXISTS olist_staging CHARACTER SET utf8mb4;
GRANT ALL PRIVILEGES ON olist_staging.* TO '${MYSQL_USER}'@'%';
FLUSH PRIVILEGES;
SQL
