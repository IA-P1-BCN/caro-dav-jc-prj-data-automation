#!/usr/bin/env bash
# David Lafuente (@davidlafuentem), assisted by OpenCode. Explicit local provisioning.
# Run inside the selected Compose mysql service, never against a shared remote server.
set -euo pipefail
set +x

fail() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }
user=${MYSQL_ETL_USER:-olist_reader}
database=${MYSQL_DATABASE:-olist}
password=${MYSQL_ETL_PASSWORD:-}
[[ "$user" =~ ^[a-zA-Z][a-zA-Z0-9_]{0,31}$ ]] || fail 'Invalid MYSQL_ETL_USER.'
[[ "$database" =~ ^[a-zA-Z][a-zA-Z0-9]{0,63}$ ]] || fail 'MYSQL_DATABASE must use letters/numbers only (no GRANT wildcard characters).'
[ "$user" != root ] && [ "$user" != "${MYSQL_USER:-}" ] || fail 'ETL account must be separate from root/importer.'
[[ "$password" =~ ^[a-zA-Z0-9_-]{32,}$ ]] || fail 'Set MYSQL_ETL_PASSWORD to at least 32 letters/numbers/underscore/hyphen.'
[ "$password" != "${MYSQL_ROOT_PASSWORD:-}" ] && [ "$password" != "${MYSQL_PASSWORD:-}" ] || fail 'Do not reuse root/importer passwords.'
[ -n "${MYSQL_ROOT_PASSWORD:-}" ] || fail 'MYSQL_ROOT_PASSWORD is required only inside the provisioning server.'
[ -n "${MYSQL_PASSWORD:-}" ] || fail 'MYSQL_PASSWORD is required for the importer.'
[ "$MYSQL_ROOT_PASSWORD" != change-me-root ] && [ "$MYSQL_PASSWORD" != change-me ] || fail 'Replace example root/importer passwords before starting services.'
[ "$MYSQL_ROOT_PASSWORD" != "$MYSQL_PASSWORD" ] || fail 'Root and importer must use different passwords.'
case "${1:-}" in
  --check-only) printf 'Private configuration fields checked; no database contacted.\n'; exit 0 ;;
  '') ;;
  *) fail 'Unknown provisioning option.' ;;
esac

# Avoid MYSQL_HOST affecting socket protocol; SQL/passwords go through stdin/environment, not argv.
unset MYSQL_HOST MYSQL_TCP_PORT
export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"
sql() { mysql --protocol=socket -uroot --batch --skip-column-names 2>/dev/null; }
existing=$(sql <<< "SELECT COUNT(*) FROM mysql.user WHERE User='$user';") || fail 'Cannot inspect local reader account.'
if [ "$existing" = 0 ]; then
  sql >/dev/null <<SQL || fail 'Reader provisioning failed; inspect local account state before retrying.'
CREATE USER '$user'@'%' IDENTIFIED BY '$password';
GRANT SELECT ON \`$database\`.* TO '$user'@'%';
SQL
elif [ "$existing" != 1 ]; then
  fail 'Reader name already has multiple host identities; no account was changed.'
fi
grants=$(sql <<< "SHOW GRANTS FOR '$user'@'%';") || fail 'Reader identity differs; no existing account was changed.'
usage="GRANT USAGE ON *.* TO \`$user\`@\`%\`"
select="GRANT SELECT ON \`$database\`.* TO \`$user\`@\`%\`"
seen_select=0
while IFS= read -r grant; do
  case "$grant" in
    "$usage") ;;
    "$select") seen_select=1 ;;
    *) fail 'Reader has unexpected privileges or roles; no existing grants/passwords were changed.' ;;
  esac
done <<< "$grants"
[ "$seen_select" = 1 ] || fail 'Existing account is not the expected SELECT-only reader; unchanged.'
printf 'ETL reader verified: SELECT only on the configured schema. Existing passwords are never reset.\n'
