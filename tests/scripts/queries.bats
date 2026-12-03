#!/usr/bin/env bats
# scripts/queries.sh with mysql stubbed: rendering of the checks and pass/fail logic.
# The real results against Olist are recorded in docs/verification/T04.md.

setup() {
  ROOT="$BATS_TEST_DIRNAME/../.."
  TMP="$(mktemp -d)"
  mkdir -p "$TMP/bin"
  PATH="$TMP/bin:$PATH"
  export MYSQL_USER=u MYSQL_PASSWORD=p
}

teardown() { rm -rf "$TMP"; }

# Fake mysql: saves each SQL text it receives (-e) and prints a 2-row result whose
# value columns are all <value>. Exits <rc>.
stub_mysql() {
  cat > "$TMP/bin/mysql" <<EOF
#!/usr/bin/env bash
while [ \$# -gt 0 ]; do [ "\$1" = -e ] && printf '%s\n' "\$2" > "$TMP/sql.\$\$.\$RANDOM"; shift; done
printf 'name\tcol2\tcol3\tcol4\n'
printf 'row\t$1\t$1\t$1\n'
exit ${2:-0}
EOF
  chmod +x "$TMP/bin/mysql"
}

@test "check passes when every check row is 0 and sends fully rendered SQL" {
  stub_mysql 0
  run bash "$ROOT/scripts/queries.sh" check
  [ "$status" -eq 0 ]
  [[ "$output" == *"query checks OK"* ]]
  grep -q 'FROM order_payments AS py' "$TMP"/sql.*           # the real queries are inlined
  run grep -l '__[A-Z]*__' "$TMP"/sql.*                      # no placeholder left
  [ "$status" -eq 1 ]
  for f in "$TMP"/sql.*; do                     # one statement per call (no ';' in comments)
    [ "$(grep -o ';' "$f" | wc -l)" -eq 1 ]
  done
}

@test "check fails when a blocking or reconciliation row is not 0" {
  stub_mysql 3
  run bash "$ROOT/scripts/queries.sh" check
  [ "$status" -ne 0 ]
  [[ "$output" == *"FAILED"* ]]
}

@test "check fails on NULL instead of 0" {
  stub_mysql NULL
  run bash "$ROOT/scripts/queries.sh" check
  [ "$status" -ne 0 ]
  [[ "$output" == *"FAILED"* ]]
}

@test "check fails when a check returns no rows" {
  printf '#!/usr/bin/env bash\nprintf "name\\tcol2\\tcol3\\tcol4\\n"\n' > "$TMP/bin/mysql"
  chmod +x "$TMP/bin/mysql"
  run bash "$ROOT/scripts/queries.sh" check
  [ "$status" -ne 0 ]
  [[ "$output" == *"FAILED"* ]]
}

@test "check fails when MySQL returns an error" {
  stub_mysql 0 1
  run bash "$ROOT/scripts/queries.sh" check
  [ "$status" -ne 0 ]
  [[ "$output" == *"did not run"* ]]
}

@test "show rejects an unknown query and a non-numeric row count" {
  stub_mysql 0
  run bash "$ROOT/scripts/queries.sh" show clientes
  [ "$status" -ne 0 ]
  [[ "$output" == *"unknown query"* ]]
  run bash "$ROOT/scripts/queries.sh" show checks/blocking  # a file that exists is not enough
  [ "$status" -ne 0 ]
  [[ "$output" == *"unknown query"* ]]
  run bash "$ROOT/scripts/queries.sh" show pedidos "5; DROP TABLE orders"
  [ "$status" -ne 0 ]
  [[ "$output" == *"rows must be a number"* ]]
}

@test "queries and checks are read-only" {
  run sh -c 'cat "$1"/*.sql "$1"/checks/*.sql | grep -iwE "insert|update|delete|drop|create|alter|rename|truncate|replace|grant|load"' _ "$ROOT/queries"
  [ "$status" -eq 1 ]                                        # grep found nothing
}
