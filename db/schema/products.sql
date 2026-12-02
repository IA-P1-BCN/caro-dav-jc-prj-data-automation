-- Column names keep the original "lenght" spelling from the source.
CREATE TABLE products (
  product_id                 CHAR(32)    NOT NULL,
  product_category_name      VARCHAR(64) NULL,
  product_name_lenght        SMALLINT    NULL,
  product_description_lenght SMALLINT    NULL,
  product_photos_qty         SMALLINT    NULL,
  product_weight_g           INT         NULL,
  product_length_cm          SMALLINT    NULL,
  product_height_cm          SMALLINT    NULL,
  product_width_cm           SMALLINT    NULL,
  PRIMARY KEY (product_id),
  KEY idx_products_category (product_category_name)
);
