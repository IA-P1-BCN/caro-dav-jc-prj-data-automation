CREATE TABLE customers (
  customer_id              CHAR(32)    NOT NULL,
  customer_unique_id       CHAR(32)    NOT NULL,
  customer_zip_code_prefix CHAR(5)     NOT NULL,
  customer_city            VARCHAR(64) NOT NULL,
  customer_state           CHAR(2)     NOT NULL,
  PRIMARY KEY (customer_id),
  KEY idx_customers_unique (customer_unique_id)
);
