-- pagos.csv (T01, "Payment dataset contract"): one row per (order_id, payment_sequential)
-- of a delivered order. Columns in contract order, native MySQL types.
-- payment_value is one record's amount: never multiplied by installments, never joined
-- with items. The join with orders is N:1 on its primary key.
SELECT
  py.order_id,
  py.payment_sequential,
  py.payment_type,
  py.payment_installments,
  py.payment_value
FROM order_payments AS py
JOIN orders AS o ON o.order_id = py.order_id
WHERE o.order_status = 'delivered'
ORDER BY py.order_id, py.payment_sequential;
