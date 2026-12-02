One `LOAD DATA` statement per table, run by `scripts/import-olist.sh` into `olist_staging`.
`__DATA_DIR__` is replaced with the raw-data directory at run time.
`ESCAPED BY ''` keeps backslashes in review comments literal; doubled quotes (`""`) are unescaped by MySQL.
Empty strings become NULL only in nullable columns (`NULLIF`); any other conversion problem shows up as a warning and stops the import.
`order_reviews` and `categoria_traduccion` come with CRLF line endings (also inside multi-line comments), so they use `LINES TERMINATED BY '\r\n'`; the other seven use LF.
