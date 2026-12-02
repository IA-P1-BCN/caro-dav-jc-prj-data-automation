#!/usr/bin/env bats
# Unit tests for scripts/lib.sh (no database, no network).

setup() {
  . "$BATS_TEST_DIRNAME/../../scripts/lib.sh"
  FIX="$BATS_TEST_DIRNAME/../fixtures"
  TMP="$(mktemp -d)"
}

teardown() { rm -rf "$TMP"; }

@test "csv_rows counts records, not lines, with quoted newlines" {
  run csv_rows "$FIX/multiline.csv"
  [ "$status" -eq 0 ]
  [ "$output" = "3" ]
}

@test "csv_rows of a header-only file is 0" {
  printf 'a,b\n' > "$TMP/h.csv"
  run csv_rows "$TMP/h.csv"
  [ "$output" = "0" ]
}

@test "the 9 files map to the 9 tables named in the brief" {
  [ "${#OLIST_FILES[@]}" -eq 9 ]
  [ "${#OLIST_TABLES[@]}" -eq 9 ]
  [ "${OLIST_TABLES[8]}" = "categoria_traduccion" ]
  [ "${OLIST_FILES[8]}" = "product_category_name_translation.csv" ]
}

@test "verify_sums accepts matching files and skips the zip entry" {
  printf 'x\n' > "$TMP/a.csv"
  printf '%s  a.csv\n%s  data.zip\n' "$(sha256 "$TMP/a.csv")" "0000" > "$TMP/SUMS"
  run verify_sums "$TMP/SUMS" "$TMP"
  [ "$status" -eq 0 ]
}

@test "verify_sums reports a changed file" {
  printf 'x\n' > "$TMP/a.csv"
  printf '%s  a.csv\n' "$(sha256 "$TMP/a.csv")" > "$TMP/SUMS"
  printf 'tampered\n' > "$TMP/a.csv"
  run verify_sums "$TMP/SUMS" "$TMP"
  [ "$status" -eq 1 ]
  [[ "$output" == *"hash mismatch: a.csv"* ]]
}

@test "verify_sums reports a missing file" {
  printf '%s  gone.csv\n' "abc" > "$TMP/SUMS"
  run verify_sums "$TMP/SUMS" "$TMP"
  [ "$status" -eq 1 ]
  [[ "$output" == *"missing: gone.csv"* ]]
}

@test "dataset_get reads values without executing the file" {
  printf 'TAG=data-v1\nASSET=x.zip\nEVIL=$(touch %s/pwned)\n' "$TMP" > "$TMP/DATASET"
  run dataset_get "$TMP/DATASET" TAG
  [ "$output" = "data-v1" ]
  dataset_get "$TMP/DATASET" EVIL >/dev/null
  [ ! -e "$TMP/pwned" ]
}

@test "dataset_get fails with a clear message when the key is missing" {
  printf 'TAG=data-v1\n' > "$TMP/DATASET"
  run bash -c 'set -euo pipefail; . "$1"; dataset_get "$2" ASSET' _ "$BATS_TEST_DIRNAME/../../scripts/lib.sh" "$TMP/DATASET"
  [ "$status" -ne 0 ]
  [[ "$output" == *"ASSET missing"* ]]
}
