CREATE TABLE order_payments (
  order_id             CHAR(32)      NOT NULL,
  payment_sequential   SMALLINT      NOT NULL,
  payment_type         VARCHAR(16)   NOT NULL,
  payment_installments SMALLINT      NOT NULL,
  payment_value        DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (order_id, payment_sequential)
);
