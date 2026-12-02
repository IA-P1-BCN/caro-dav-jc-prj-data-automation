#!/usr/bin/env bash
# Shared helpers for the dataset and import scripts. Source it; do not run it.
# shellcheck disable=SC2034  # variables are used by the scripts that source this file

# CSV file -> MySQL table, in load order. Names fixed by the brief.
OLIST_FILES=(
  olist_customers_dataset.csv
  olist_orders_dataset.csv
  olist_order_items_dataset.csv
  olist_order_payments_dataset.csv
  olist_order_reviews_dataset.csv
  olist_products_dataset.csv
  olist_sellers_dataset.csv
  olist_geolocation_dataset.csv
  product_category_name_translation.csv
)
OLIST_TABLES=(
  customers
  orders
  order_items
  order_payments
  order_reviews
  products
  sellers
  geolocation
  categoria_traduccion
)

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*" >&2; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# sha256 of one file, printed as the bare hash (GNU/BusyBox sha256sum or macOS shasum).
sha256() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | cut -d' ' -f1
  else
    shasum -a 256 "$1" | cut -d' ' -f1
  fi
}

# Read KEY=value pairs from data/DATASET without executing it.
# Usage: dataset_get <file> <KEY>
dataset_get() {
  local value
  # `|| true`: a missing key must reach the clear `die` below, not abort silently under pipefail.
  value=$(grep -E "^$2=" "$1" | head -n1 | cut -d= -f2- || true)
  [ -n "$value" ] || die "$2 missing in $1"
  printf '%s' "$value"
}

# Expected hash of <name> from a SHA256SUMS file ("<hash>  <name>" lines).
expected_sum() {
  awk -v n="$2" '$2 == n { print $1; found=1 } END { if (!found) exit 1 }' "$1"
}

# Check every file listed in <sums> that lives in <dir> (CSV files only unless
# INCLUDE_ZIP=1). Prints one line per problem, returns 1 if any.
verify_sums() {
  local sums=$1 dir=$2 bad=0 hash name actual
  while read -r hash name; do
    [ -n "$name" ] || continue
    case "$name" in *.zip) [ "${INCLUDE_ZIP:-0}" = 1 ] || continue ;; esac
    if [ ! -f "$dir/$name" ]; then
      printf 'missing: %s\n' "$name" >&2; bad=1; continue
    fi
    actual=$(sha256 "$dir/$name")
    if [ "$actual" != "$hash" ]; then
      printf 'hash mismatch: %s\n' "$name" >&2; bad=1
    fi
  done < "$sums"
  return "$bad"
}

# Number of CSV data rows (header excluded). Counts records, not lines:
# a line ends a record only when the running count of '"' is even, so
# quoted fields with embedded newlines (review comments) count once.
csv_rows() {
  awk '{ q += gsub(/"/, "\""); if (q % 2 == 0) { n++; q = 0 } } END { print (n > 0 ? n - 1 : 0) }' "$1"
}
