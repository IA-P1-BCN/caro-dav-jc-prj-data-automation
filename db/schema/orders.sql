CREATE TABLE orders (
  order_id                      CHAR(32)    NOT NULL,
  customer_id                   CHAR(32)    NOT NULL,
  order_status                  VARCHAR(16) NOT NULL,
  order_purchase_timestamp      DATETIME    NOT NULL,
  order_approved_at             DATETIME    NULL,
  order_delivered_carrier_date  DATETIME    NULL,
  order_delivered_customer_date DATETIME    NULL,
  order_estimated_delivery_date DATETIME    NOT NULL,
  PRIMARY KEY (order_id),
  KEY idx_orders_customer (customer_id),
  KEY idx_orders_status (order_status)
);
