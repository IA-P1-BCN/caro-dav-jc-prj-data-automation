#!/usr/bin/env bash
# Download the Olist dataset from this repo's GitHub release and verify it.
# No credentials needed. Hashes are checked against the COMMITTED data/SHA256SUMS,
# so a replaced release asset is detected. On any mismatch data/raw is left as it was.
# Run through `task data:fetch` (inside the fetch container) or directly with bash.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=scripts/lib.sh
. "$SCRIPT_DIR/lib.sh"

DATA_ROOT=${DATA_ROOT:-$SCRIPT_DIR/../data}
RAW_DIR=$DATA_ROOT/raw
SUMS_FILE=$DATA_ROOT/SHA256SUMS
DATASET_FILE=$DATA_ROOT/DATASET

[ -f "$DATASET_FILE" ] || die "$DATASET_FILE not found"
[ -f "$SUMS_FILE" ] || die "$SUMS_FILE not found"
REPO=$(dataset_get "$DATASET_FILE" REPO)
TAG=$(dataset_get "$DATASET_FILE" TAG)
ASSET=$(dataset_get "$DATASET_FILE" ASSET)

if verify_sums "$SUMS_FILE" "$RAW_DIR" 2>/dev/null; then
  log "data/raw already matches $TAG; nothing to do"
  exit 0
fi

URL=${DATASET_URL:-https://github.com/$REPO/releases/download/$TAG/$ASSET}
tmp=$(mktemp -d)
# Also remove half-copied files if the copy into data/raw fails midway.
trap 'rm -rf "$tmp"; rm -f "$RAW_DIR"/.*.part' EXIT

log "downloading $TAG/$ASSET"
curl -fsSL --retry 3 -o "$tmp/$ASSET" "$URL" || die "download failed: $URL"

want=$(expected_sum "$SUMS_FILE" "$ASSET") || die "$ASSET has no entry in $SUMS_FILE"
[ "$(sha256 "$tmp/$ASSET")" = "$want" ] || die "$ASSET hash mismatch; data/raw untouched"

mkdir -p "$tmp/csv"
unzip -q -o "$tmp/$ASSET" -d "$tmp/csv"
verify_sums "$SUMS_FILE" "$tmp/csv" || die "CSV hash mismatch inside $ASSET; data/raw untouched"

mkdir -p "$RAW_DIR"
for f in "${OLIST_FILES[@]}"; do
  cp "$tmp/csv/$f" "$RAW_DIR/.$f.part"
  mv "$RAW_DIR/.$f.part" "$RAW_DIR/$f"
done
verify_sums "$SUMS_FILE" "$RAW_DIR" || die "verification failed after copy"
log "data/raw ready: 9 CSV files from $TAG, hashes OK"
