#!/usr/bin/env bash
# Maintainers only: download the Olist dataset from Kaggle, record its hashes and
# publish it, unmodified, as a NEW release of this repo.
#
#   scripts/publish-dataset.sh <tag> [--dry-run]
#
# - Refuses an existing tag: every update is a new tag (data-v2, ...), old ones stay reproducible.
# - Writes data/SHA256SUMS and data/DATASET (commit them in a PR).
# - --dry-run does everything except creating the release.
# Needs: curl, unzip, gh (logged in with write access). Kaggle needs no token for this public dataset.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=scripts/lib.sh
. "$SCRIPT_DIR/lib.sh"

usage="usage: $0 data-vN [--dry-run]"
TAG=${1:-}
DRY_RUN=0
case "$#:${2:-}" in
  1:) ;;
  2:--dry-run) DRY_RUN=1 ;;
  *) die "$usage" ;;   # any other argument (e.g. a typo of --dry-run) must not publish
esac
[[ "$TAG" =~ ^data-v[0-9]+$ ]] || die "$usage"

DATA_ROOT=${DATA_ROOT:-$SCRIPT_DIR/../data}
REPO=${REPO:-IA-P1-BCN/caro-dav-jc-prj-data-automation}
ASSET=brazilian-ecommerce.zip
KAGGLE_SLUG=olistbr/brazilian-ecommerce
KAGGLE_URL=${KAGGLE_URL:-https://www.kaggle.com/api/v1/datasets/download/$KAGGLE_SLUG}

if [ "$DRY_RUN" = 0 ]; then
  command -v gh >/dev/null || die "gh CLI not found"
  if gh release view "$TAG" --repo "$REPO" >/dev/null 2>&1; then
    die "release $TAG already exists; use a new tag (never overwrite a published dataset)"
  fi
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

log "downloading $KAGGLE_SLUG from Kaggle"
curl -fsSL --retry 3 -o "$tmp/$ASSET" "$KAGGLE_URL" || die "Kaggle download failed"
mkdir -p "$tmp/csv"
unzip -q "$tmp/$ASSET" -d "$tmp/csv"
for f in "${OLIST_FILES[@]}"; do
  [ -f "$tmp/csv/$f" ] || die "expected file missing from the Kaggle zip: $f"
done

{
  printf '%s  %s\n' "$(sha256 "$tmp/$ASSET")" "$ASSET"
  for f in "${OLIST_FILES[@]}"; do
    printf '%s  %s\n' "$(sha256 "$tmp/csv/$f")" "$f"
  done
} > "$tmp/SHA256SUMS"

if [ -f "$DATA_ROOT/SHA256SUMS" ]; then
  log "hash changes vs the committed data/SHA256SUMS:"
  diff "$DATA_ROOT/SHA256SUMS" "$tmp/SHA256SUMS" >&2 && log "    (none)" || true
fi

today=$(date -u +%Y-%m-%d)
cat > "$tmp/notes.md" <<EOF
Olist "Brazilian E-Commerce Public Dataset", **unmodified**, downloaded from Kaggle on $today.

- Source: https://www.kaggle.com/datasets/$KAGGLE_SLUG
- Author: Olist. License: CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/), non-commercial use with attribution.
- Contents: \`$ASSET\` (the 9 original CSV files) and \`SHA256SUMS\`.
- Get it with \`task data:fetch\`; hashes are checked against \`data/SHA256SUMS\` in the repo.
EOF

write_metadata() {
  cp "$tmp/SHA256SUMS" "$DATA_ROOT/SHA256SUMS"
  printf 'REPO=%s\nTAG=%s\nASSET=%s\nSOURCE=https://www.kaggle.com/datasets/%s\nDOWNLOADED=%s\n' \
    "$REPO" "$TAG" "$ASSET" "$KAGGLE_SLUG" "$today" > "$DATA_ROOT/DATASET"
  log "wrote data/SHA256SUMS and data/DATASET for $TAG"
}

if [ "$DRY_RUN" = 1 ]; then
  write_metadata
  log "dry run: release not created. Notes would be:"
  cat "$tmp/notes.md" >&2
  exit 0
fi

# Metadata is written only after the release exists, so a failed upload
# never leaves data/ pointing at a tag that was not published.
gh release create "$TAG" --repo "$REPO" --title "Olist dataset ($TAG)" \
  --notes-file "$tmp/notes.md" "$tmp/$ASSET" "$tmp/SHA256SUMS"
write_metadata
log "published $TAG. Commit data/SHA256SUMS and data/DATASET in a PR."
