#!/usr/bin/env bash
# Read-only: row count of each Olist table and orders per status.
# Run through `task db:counts` (inside the importer container).
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=scripts/lib.sh
. "$SCRIPT_DIR/lib.sh"

: "${MYSQL_USER:?MYSQL_USER not set}"
: "${MYSQL_PASSWORD:?MYSQL_PASSWORD not set}"
export MYSQL_PWD="$MYSQL_PASSWORD"
DB=${MYSQL_DATABASE:-olist}

sql() { mysql -h "${DB_HOST:-mysql}" -u "$MYSQL_USER" --table "$DB" "$@"; }

union=""
for table in "${OLIST_TABLES[@]}"; do
  union+="${union:+ UNION ALL }SELECT '$table' AS table_name, COUNT(*) AS row_count FROM \`$table\`"
done
sql -e "$union;"
sql -e "SELECT order_status, COUNT(*) AS orders FROM orders GROUP BY order_status ORDER BY orders DESC;"
