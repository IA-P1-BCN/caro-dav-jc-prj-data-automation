-- Source warnings (T01): reported, never blocking, never deleted. Values describe the
-- delivered population as the queries export it. Date rules follow T01 "KPI definitions":
-- actual delivery is compared by date-time, the estimated date by day.
WITH
  pedidos   AS (__PEDIDOS__),
  articulos AS (__ARTICULOS__),
  pagos     AS (__PAGOS__),
  -- Grain rule: items and payments are aggregated to one row per order SEPARATELY,
  -- then joined from pedidos (inner join: the diagnostic needs both sides). Never join items
  -- with payments before summing.
  art_pedido AS (SELECT order_id, SUM(price) + SUM(freight_value) AS productos_flete
                 FROM articulos GROUP BY order_id),
  pag_pedido AS (SELECT order_id, SUM(payment_value) AS pagado FROM pagos GROUP BY order_id)
SELECT 'pedidos entregados sin ningún pago' AS aviso, COUNT(*) AS casos FROM pedidos AS pe
  WHERE NOT EXISTS (SELECT 1 FROM pagos AS py WHERE py.order_id = pe.order_id)
UNION ALL SELECT 'pedidos sin fecha de entrega al cliente', COUNT(*) FROM pedidos
  WHERE order_delivered_customer_date IS NULL
UNION ALL SELECT 'pedidos sin fecha estimada', COUNT(*) FROM pedidos
  WHERE order_estimated_delivery_date IS NULL
UNION ALL SELECT 'pedidos con entrega (fecha-hora) anterior a la compra', COUNT(*) FROM pedidos
  WHERE order_delivered_customer_date < order_purchase_timestamp
UNION ALL SELECT 'pedidos con fecha estimada (día) anterior a la compra', COUNT(*) FROM pedidos
  WHERE DATE(order_estimated_delivery_date) < DATE(order_purchase_timestamp)
UNION ALL SELECT 'artículos sin categoría', COUNT(*) FROM articulos
  WHERE product_category_name IS NULL
UNION ALL SELECT 'artículos con categoría sin traducción', COUNT(*) FROM articulos
  WHERE product_category_name IS NOT NULL AND product_category_name_english IS NULL
UNION ALL SELECT 'traducciones cuya categoría no usa ningún producto (T01: investigar)', COUNT(*)
  FROM categoria_traduccion AS t
  WHERE NOT EXISTS (SELECT 1 FROM products AS p WHERE p.product_category_name = t.product_category_name)
UNION ALL SELECT 'pagos con 0 cuotas', COUNT(*) FROM pagos WHERE payment_installments = 0
UNION ALL SELECT 'pagos con importe 0.00', COUNT(*) FROM pagos WHERE payment_value = 0
UNION ALL SELECT 'pagos con payment_type no reconocido (not_defined o nuevo)', COUNT(*) FROM pagos
  WHERE payment_type NOT IN ('credit_card', 'boleto', 'voucher', 'debit_card')
UNION ALL SELECT 'pedidos con pago distinto de productos + flete (diagnóstico)', COUNT(*)
  FROM pedidos AS pe
  JOIN art_pedido AS a ON a.order_id = pe.order_id
  JOIN pag_pedido AS g ON g.order_id = pe.order_id
  WHERE a.productos_flete <> g.pagado;
