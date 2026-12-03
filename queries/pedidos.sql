-- pedidos.csv (T01, "Order dataset contract"): one row per delivered order_id.
-- Columns in contract order. Native MySQL types (DATETIME, CHAR), the ETL writes the CSV format.
-- LEFT JOIN on purpose: an order whose customer is missing keeps its row with NULL
-- customer fields, so `task queries:check` blocks it instead of the join hiding it.
-- customers.customer_id is the primary key, so the join never multiplies orders.
SELECT
  o.order_id,
  c.customer_unique_id,
  c.customer_state,
  o.order_status,
  o.order_purchase_timestamp,
  o.order_delivered_customer_date,
  o.order_estimated_delivery_date
FROM orders AS o
LEFT JOIN customers AS c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
ORDER BY o.order_id;
