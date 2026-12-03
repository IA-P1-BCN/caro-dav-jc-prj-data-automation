#!/usr/bin/env bash
# Read-only helpers for the T04 queries in queries/. Run inside the importer container:
#   task queries:show Q=pedidos [N=5]   header, first N rows and row count of one query
#   task queries:check                  blocking checks + reconciliation (exit 1 if any fails),
#                                       then source warnings and real multi-item/payment examples
# Nothing is written to MySQL: every statement is a SELECT.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=scripts/lib.sh
. "$SCRIPT_DIR/lib.sh"

: "${MYSQL_USER:?MYSQL_USER not set}"
: "${MYSQL_PASSWORD:?MYSQL_PASSWORD not set}"
export MYSQL_PWD="$MYSQL_PASSWORD"
DB=${MYSQL_DATABASE:-olist}
QUERIES_DIR=${QUERIES_DIR:-$SCRIPT_DIR/../queries}
QUERY_NAMES=(pedidos articulos pagos)

sql() { mysql -h "${DB_HOST:-mysql}" -u "$MYSQL_USER" "$DB" "$@"; }

# Query text without its final ';', ready to be used as a CTE body or subquery.
query_body() {
  local file=$QUERIES_DIR/$1.sql
  case " ${QUERY_NAMES[*]} " in
    *" $1 "*) ;;
    *) die "unknown query: $1 (expected one of: ${QUERY_NAMES[*]})" ;;
  esac
  [ -f "$file" ] || die "query file not found: $file"
  sed -e 's/;[[:space:]]*$//' "$file"
}

# Check file with __PEDIDOS__, __ARTICULOS__ and __PAGOS__ replaced by the queries.
render() {
  local text name upper body
  text=$(cat "$QUERIES_DIR/checks/$1.sql") || return 1
  shopt -u patsub_replacement 2>/dev/null || true   # bash >= 5.2: '&' must stay literal
  for name in "${QUERY_NAMES[@]}"; do
    upper=$(printf '%s' "$name" | tr '[:lower:]' '[:upper:]')
    body=$(query_body "$name") || return 1
    text=${text//__${upper}__/$body}
  done
  case "$text" in *__[A-Z]*__*) die "unreplaced placeholder in checks/$1.sql" ;; esac
  printf '%s\n' "$text"
}

# Run a rendered check and print it as an aligned table. Returns 1 unless there is at
# least one row and column <col> of every row is exactly zero: NULL, an empty or missing
# value and any non-numeric text fail too.
run_assert() {
  local check=$1 col=$2 out
  local text
  text=$(render "$check") || return 1
  # Explicit checks: set -e does not apply inside a function called from `||`.
  out=$(sql --batch -e "$text") || { printf 'ERROR: %s.sql did not run\n' "$check" >&2; return 1; }
  printf '%s\n' "$out" | awk -F'\t' -v col="$col" '
    { line = ""; for (i = 1; i <= NF; i++) line = line sprintf(i == 1 ? "%-62s" : "%18s", $i); print line }
    NR > 1 && (NF < col || $col !~ /^-?0+(\.0+)?$/) { bad = 1 }
    END { exit (bad || NR <= 1) }'
}

show_table() {
  local text
  text=$(render "$1") || return 1
  sql --table -e "$text"
}

cmd_show() {
  local name=${1:?usage: queries.sh show <name> [rows]} rows=${2:-5} body
  [[ "$rows" =~ ^[0-9]+$ ]] || die "rows must be a number"
  body=$(query_body "$name")
  log "$name: first $rows rows"
  sql --table -e "$body LIMIT $rows;"   # LIMIT on the query itself keeps its ORDER BY
  sql --table -e "SELECT COUNT(*) AS filas FROM ($body) AS q;"
}

cmd_check() {
  local failed=0
  log "blocking checks (every row must be 0)"
  run_assert blocking 2 || failed=1
  log "reconciliation against the source tables (every diferencia must be 0)"
  run_assert reconcile 4 || failed=1
  log "source warnings (reported, not blocking)"
  show_table diagnostics || failed=1
  log "real orders with several items and several payments"
  show_table examples || failed=1
  [ "$failed" = 0 ] || die "query checks FAILED: see the rows that are not 0 above"
  log "query checks OK"
}

case "${1:-}" in
  show) shift; cmd_show "$@" ;;
  check) cmd_check ;;
  *) die "usage: queries.sh show <pedidos|articulos|pagos> [rows] | check" ;;
esac
