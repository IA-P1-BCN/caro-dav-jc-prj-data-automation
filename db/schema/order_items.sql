CREATE TABLE order_items (
  order_id            CHAR(32)      NOT NULL,
  order_item_id       SMALLINT      NOT NULL,
  product_id          CHAR(32)      NOT NULL,
  seller_id           CHAR(32)      NOT NULL,
  shipping_limit_date DATETIME      NOT NULL,
  price               DECIMAL(10,2) NOT NULL,
  freight_value       DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (order_id, order_item_id),
  KEY idx_items_product (product_id),
  KEY idx_items_seller (seller_id)
);
