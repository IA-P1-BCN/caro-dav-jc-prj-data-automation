CREATE TABLE sellers (
  seller_id              CHAR(32)    NOT NULL,
  seller_zip_code_prefix CHAR(5)     NOT NULL,
  seller_city            VARCHAR(64) NOT NULL,
  seller_state           CHAR(2)     NOT NULL,
  PRIMARY KEY (seller_id)
);
