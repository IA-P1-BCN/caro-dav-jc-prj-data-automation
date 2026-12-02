#!/usr/bin/env bash
# Import the 9 original Olist CSVs into MySQL, safely.
#   1. verify file hashes against the committed data/SHA256SUMS
#   2. refuse if any target table already exists (no append, no silent replace)
#   3. load into the staging schema, check row counts and load warnings
#   4. move all 9 tables to the target schema in one atomic RENAME TABLE
# Run through `task db:import` (inside the importer container).
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=scripts/lib.sh
. "$SCRIPT_DIR/lib.sh"

DATA_DIR=${DATA_DIR:-/data/raw}
SUMS_FILE=${SUMS_FILE:-/data/SHA256SUMS}
DB_DIR=${DB_DIR:-/db}
DB_HOST=${DB_HOST:-mysql}
TARGET_DB=${MYSQL_DATABASE:-olist}
STAGING_DB=${STAGING_DB:-olist_staging}
BRIEF_ORDERS=99441

: "${MYSQL_USER:?MYSQL_USER not set (see .env.example)}"
: "${MYSQL_PASSWORD:?MYSQL_PASSWORD not set (see .env.example)}"
# The client reads the password from the environment, never from the command line.
export MYSQL_PWD="$MYSQL_PASSWORD"

sql() { mysql -h "$DB_HOST" -u "$MYSQL_USER" --batch --skip-column-names "$@"; }

in_list() { local s="" t; for t in "${OLIST_TABLES[@]}"; do s+="${s:+,}'$t'"; done; printf '%s' "$s"; }

log "1/5 verifying dataset hashes in $DATA_DIR"
[ -f "$SUMS_FILE" ] || die "$SUMS_FILE not found"
verify_sums "$SUMS_FILE" "$DATA_DIR" || die "dataset does not match $SUMS_FILE; run 'task data:fetch'"

log "2/5 checking that '$TARGET_DB' has none of the 9 tables"
existing=$(sql -e "SELECT GROUP_CONCAT(table_name) FROM information_schema.tables
  WHERE table_schema = '$TARGET_DB' AND table_name IN ($(in_list));")
if [ -n "$existing" ] && [ "$existing" != "NULL" ]; then
  # Opt-in for `task demo`: a complete previous import is not an error.
  # A partial set is impossible after an atomic RENAME, but it is still refused.
  n_existing=$(printf '%s' "$existing" | tr ',' '\n' | grep -c .)
  if [ "${SKIP_IF_IMPORTED:-0}" = 1 ] && [ "$n_existing" = "${#OLIST_TABLES[@]}" ]; then
    log "all 9 tables already in '$TARGET_DB'; skipping import (nothing changed)"
    exit 0
  fi
  die "refusing to import: '$TARGET_DB' already has: $existing.
Nothing was changed. To reimport on purpose, see docs/setup-docker.md (Reimport)."
fi

log "3/5 loading into '$STAGING_DB'"
declare -A expected
for i in "${!OLIST_TABLES[@]}"; do
  table=${OLIST_TABLES[$i]}
  file=${OLIST_FILES[$i]}
  expected[$table]=$(csv_rows "$DATA_DIR/$file")
  sql "$STAGING_DB" -e "DROP TABLE IF EXISTS \`$table\`;"
  sql "$STAGING_DB" < "$DB_DIR/schema/$table.sql"
  load=$(sed "s#__DATA_DIR__#$DATA_DIR#" "$DB_DIR/load/$table.sql")
  # Same session: the warning count first, then up to 10 warnings for diagnosis.
  result=$(sql --local-infile=1 "$STAGING_DB" -e "$load SELECT @@warning_count; SHOW WARNINGS LIMIT 10;")
  warnings=$(printf '%s\n' "$result" | head -n1)
  if [ "$warnings" != "0" ]; then
    printf '%s\n' "$result" | tail -n +2 >&2
    die "$table: $warnings warnings while loading $file; target untouched"
  fi
  log "    $table loaded"
done

log "4/5 validating row counts"
for table in "${OLIST_TABLES[@]}"; do
  got=$(sql "$STAGING_DB" -e "SELECT COUNT(*) FROM \`$table\`;")
  [ "$got" = "${expected[$table]}" ] \
    || die "$table: $got rows in MySQL but ${expected[$table]} in the CSV; target untouched"
done

log "5/5 moving tables to '$TARGET_DB' (one atomic RENAME TABLE)"
renames=""
for table in "${OLIST_TABLES[@]}"; do
  renames+="${renames:+, }\`$STAGING_DB\`.\`$table\` TO \`$TARGET_DB\`.\`$table\`"
done
sql -e "RENAME TABLE $renames;"

printf '\n%-22s %10s\n' table rows
for table in "${OLIST_TABLES[@]}"; do
  printf '%-22s %10s\n' "$table" "${expected[$table]}"
done
if [ "${expected[orders]}" != "$BRIEF_ORDERS" ]; then
  log "NOTE: orders has ${expected[orders]} rows; the brief says $BRIEF_ORDERS. Document the difference."
fi
log "import finished"
