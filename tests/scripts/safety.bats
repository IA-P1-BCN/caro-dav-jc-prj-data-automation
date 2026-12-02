#!/usr/bin/env bats
# Safety refusals of the import, fetch and publish scripts, with gh/mysql/curl stubbed.

setup() {
  ROOT="$BATS_TEST_DIRNAME/../.."
  TMP="$(mktemp -d)"
  mkdir -p "$TMP/bin"
  PATH="$TMP/bin:$PATH"
}

teardown() { rm -rf "$TMP"; }

stub() { printf '#!/usr/bin/env bash\n%s\n' "$2" > "$TMP/bin/$1"; chmod +x "$TMP/bin/$1"; }

@test "publish refuses a tag that already exists" {
  stub gh 'exit 0'                       # gh release view succeeds = tag exists
  stub curl 'echo "curl must not run" >&2; exit 99'
  run bash "$ROOT/scripts/publish-dataset.sh" data-v1
  [ "$status" -ne 0 ]
  [[ "$output" == *"already exists"* ]]
}

@test "publish rejects a malformed tag" {
  run bash "$ROOT/scripts/publish-dataset.sh" v1
  [ "$status" -ne 0 ]
  [[ "$output" == *"usage"* ]]
}

@test "import refuses when target tables exist and changes nothing" {
  mkdir -p "$TMP/raw"
  : > "$TMP/SUMS"                         # nothing to verify
  stub mysql 'for a in "$@"; do case "$a" in *information_schema*) echo "orders"; exit 0;; esac; done
echo "unexpected mysql call: $*" >> "'"$TMP"'/calls"; exit 0'
  MYSQL_USER=u MYSQL_PASSWORD=p DATA_DIR="$TMP/raw" SUMS_FILE="$TMP/SUMS" DB_DIR="$ROOT/db" \
    run bash "$ROOT/scripts/import-olist.sh"
  [ "$status" -ne 0 ]
  [[ "$output" == *"refusing to import"* ]]
  [ ! -e "$TMP/calls" ]                   # no DROP/CREATE/LOAD/RENAME issued
}

@test "import stops before touching MySQL when a hash does not match" {
  mkdir -p "$TMP/raw"
  printf 'x\n' > "$TMP/raw/olist_orders_dataset.csv"
  printf '%s  olist_orders_dataset.csv\n' "0000" > "$TMP/SUMS"
  stub mysql 'echo called >> "'"$TMP"'/calls"'
  MYSQL_USER=u MYSQL_PASSWORD=p DATA_DIR="$TMP/raw" SUMS_FILE="$TMP/SUMS" \
    run bash "$ROOT/scripts/import-olist.sh"
  [ "$status" -ne 0 ]
  [ ! -e "$TMP/calls" ]
}

@test "fetch leaves data/raw untouched when the download hash is wrong" {
  mkdir -p "$TMP/data/raw"
  printf 'keep\n' > "$TMP/data/raw/existing.csv"
  printf 'REPO=o/r\nTAG=data-v1\nASSET=d.zip\n' > "$TMP/data/DATASET"
  printf '%s  d.zip\n%s  olist_orders_dataset.csv\n' "0000" "1111" > "$TMP/data/SHA256SUMS"
  stub curl 'while [ $# -gt 0 ]; do [ "$1" = -o ] && { echo fake > "$2"; }; shift; done'
  DATA_ROOT="$TMP/data" run bash "$ROOT/scripts/fetch-dataset.sh"
  [ "$status" -ne 0 ]
  [[ "$output" == *"hash mismatch"* ]]
  [ "$(ls "$TMP/data/raw")" = "existing.csv" ]
}

@test "import with SKIP_IF_IMPORTED skips only when all 9 tables exist" {
  : > "$TMP/SUMS"
  stub mysql 'for a in "$@"; do case "$a" in *information_schema*) echo "customers,orders,order_items,order_payments,order_reviews,products,sellers,geolocation,categoria_traduccion"; exit 0;; esac; done
echo "unexpected: $*" >> "'"$TMP"'/calls"'
  MYSQL_USER=u MYSQL_PASSWORD=p SKIP_IF_IMPORTED=1 DATA_DIR="$TMP" SUMS_FILE="$TMP/SUMS" \
    run bash "$ROOT/scripts/import-olist.sh"
  [ "$status" -eq 0 ]
  [[ "$output" == *"skipping import"* ]]
  [ ! -e "$TMP/calls" ]
}

@test "import with SKIP_IF_IMPORTED still refuses a partial set of tables" {
  : > "$TMP/SUMS"
  stub mysql 'for a in "$@"; do case "$a" in *information_schema*) echo "orders"; exit 0;; esac; done'
  MYSQL_USER=u MYSQL_PASSWORD=p SKIP_IF_IMPORTED=1 DATA_DIR="$TMP" SUMS_FILE="$TMP/SUMS" \
    run bash "$ROOT/scripts/import-olist.sh"
  [ "$status" -ne 0 ]
  [[ "$output" == *"refusing to import"* ]]
}

@test "publish rejects an unknown second argument instead of publishing" {
  stub gh 'echo "gh must not run" >&2; exit 99'
  run bash "$ROOT/scripts/publish-dataset.sh" data-v9 --dryrun
  [ "$status" -ne 0 ]
  [[ "$output" == *"usage"* ]]
  [[ "$output" != *"gh must not run"* ]]
}
