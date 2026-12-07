#!/usr/bin/env bats
# David Lafuente (@davidlafuentem), assisted by OpenCode. Stubbed MySQL only.
setup() {
  ROOT="$BATS_TEST_DIRNAME/../.."
  TMP=$(mktemp -d)
  mkdir "$TMP/bin"
  export PATH="$TMP/bin:$PATH"
  export MYSQL_DATABASE=olist MYSQL_USER=importer MYSQL_ETL_USER=olist_reader
  export MYSQL_ROOT_PASSWORD=synthetic-root MYSQL_PASSWORD=synthetic-importer
  export MYSQL_ETL_PASSWORD=synthetic_reader_password_1234567890123456
  export CALLS="$TMP/calls"
  cat > "$TMP/bin/mysql" <<'STUB'
#!/usr/bin/env bash
sql=$(cat)
printf '%s\n' "$sql" >> "$CALLS"
[[ "$*" != *"$MYSQL_ETL_PASSWORD"* ]] || exit 99
case "$sql" in
  *'COUNT(*)'*) echo "${EXISTING:-0}" ;;
  *'SHOW GRANTS'*)
    echo 'GRANT USAGE ON *.* TO `olist_reader`@`%`'
    if [ "${BROAD:-0}" = 1 ]; then
      echo 'GRANT ALL PRIVILEGES ON `olist`.* TO `olist_reader`@`%`'
    else
      echo 'GRANT SELECT ON `olist`.* TO `olist_reader`@`%`'
    fi ;;
esac
STUB
  chmod +x "$TMP/bin/mysql"
}
teardown() { rm -rf "$TMP"; }

@test "reader preflight never connects to mysql" {
  run bash "$ROOT/scripts/configure-etl-reader.sh" --check-only
  [ "$status" -eq 0 ]
  [ ! -e "$CALLS" ]
}
@test "reader uses stdin and grants only SELECT for a new identity" {
  run bash "$ROOT/scripts/configure-etl-reader.sh"
  [ "$status" -eq 0 ]
  grep -q 'CREATE USER' "$CALLS"
  grep -q 'GRANT SELECT' "$CALLS"
  [[ "$output" != *"$MYSQL_ETL_PASSWORD"* ]]
}
@test "existing reader is checked without changing grants or password" {
  export EXISTING=1
  run bash "$ROOT/scripts/configure-etl-reader.sh"
  [ "$status" -eq 0 ]
  ! grep -Eq 'CREATE|ALTER|REVOKE|^GRANT ' "$CALLS"
}
@test "overprivileged existing identity is refused without repair" {
  export EXISTING=1 BROAD=1
  run bash "$ROOT/scripts/configure-etl-reader.sh"
  [ "$status" -ne 0 ]
  [[ "$output" == *"unexpected privileges"* ]]
  ! grep -Eq 'CREATE|ALTER|REVOKE|^GRANT ' "$CALLS"
}
@test "unsafe password account or database fails before contacting mysql" {
  export MYSQL_ETL_PASSWORD="bad'password"
  run bash "$ROOT/scripts/configure-etl-reader.sh"
  [ "$status" -ne 0 ]
  [ ! -e "$CALLS" ]
  export MYSQL_ETL_PASSWORD=synthetic_reader_password_1234567890123456 MYSQL_ETL_USER=root
  run bash "$ROOT/scripts/configure-etl-reader.sh"
  [ "$status" -ne 0 ]
  [ ! -e "$CALLS" ]
  export MYSQL_ETL_USER=olist_reader MYSQL_DATABASE='olist_db'
  run bash "$ROOT/scripts/configure-etl-reader.sh"
  [ "$status" -ne 0 ]
  [ ! -e "$CALLS" ]
}
