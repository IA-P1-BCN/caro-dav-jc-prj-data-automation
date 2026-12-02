LOAD DATA LOCAL INFILE '__DATA_DIR__/product_category_name_translation.csv'
INTO TABLE categoria_traduccion
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
LINES TERMINATED BY '\r\n'  -- this source file uses CRLF
IGNORE 1 LINES
(product_category_name, product_category_name_english);
