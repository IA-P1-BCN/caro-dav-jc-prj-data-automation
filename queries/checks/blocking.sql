-- Blocking checks (T01, "Blocking errors and source warnings"). Every row must be 0.
-- The three CTE placeholders below are replaced by the query files, so the checks always
-- test the exact queries the ETL consumes. Text comparisons that must match exactly use
-- utf8mb4_bin, because the default collation ignores case ('DELIVERED', 'sp'). Run with `task queries:check`.
WITH
  pedidos   AS (__PEDIDOS__),
  articulos AS (__ARTICULOS__),
  pagos     AS (__PAGOS__)
SELECT 'pedidos: order_id repetido' AS comprobacion, COUNT(*) AS problemas
  FROM (SELECT order_id FROM pedidos GROUP BY order_id HAVING COUNT(*) > 1) AS d
UNION ALL SELECT 'pedidos: campo obligatorio vacío', COUNT(*) FROM pedidos
  WHERE order_id IS NULL OR order_id = '' OR customer_unique_id IS NULL OR customer_unique_id = ''
     OR customer_state IS NULL OR order_status IS NULL OR order_purchase_timestamp IS NULL
UNION ALL SELECT 'pedidos: estado distinto de delivered', COUNT(*) FROM pedidos
  WHERE order_status COLLATE utf8mb4_bin <> 'delivered'
UNION ALL SELECT 'pedidos: customer_state no es una UF', COUNT(*) FROM pedidos
  WHERE customer_state COLLATE utf8mb4_bin NOT IN ('AC','AL','AP','AM','BA','CE','DF','ES','GO','MA','MT','MS','MG','PA',
                               'PB','PR','PE','PI','RJ','RN','RS','RO','RR','SC','SP','SE','TO')
UNION ALL SELECT 'pedidos: pedido sin artículos', COUNT(*) FROM pedidos AS pe
  WHERE NOT EXISTS (SELECT 1 FROM articulos AS a WHERE a.order_id = pe.order_id)
UNION ALL SELECT 'articulos: (order_id, order_item_id) repetido', COUNT(*)
  FROM (SELECT order_id, order_item_id FROM articulos
        GROUP BY order_id, order_item_id HAVING COUNT(*) > 1) AS d
UNION ALL SELECT 'articulos: campo obligatorio vacío', COUNT(*) FROM articulos
  WHERE order_id IS NULL OR order_id = '' OR order_item_id IS NULL
     OR product_id IS NULL OR product_id = '' OR seller_id IS NULL OR seller_id = ''
     OR price IS NULL OR freight_value IS NULL
UNION ALL SELECT 'articulos: order_item_id <= 0, price <= 0 o freight_value < 0', COUNT(*)
  FROM articulos WHERE order_item_id <= 0 OR price <= 0 OR freight_value < 0
UNION ALL SELECT 'articulos: sin pedido exportado', COUNT(*) FROM articulos AS a
  WHERE NOT EXISTS (SELECT 1 FROM pedidos AS pe WHERE pe.order_id = a.order_id)
UNION ALL SELECT 'articulos: producto o vendedor inexistente', COUNT(*) FROM articulos AS a
  WHERE NOT EXISTS (SELECT 1 FROM products AS p WHERE p.product_id = a.product_id)
     OR NOT EXISTS (SELECT 1 FROM sellers AS s WHERE s.seller_id = a.seller_id)
UNION ALL SELECT 'articulos: traducción sin categoría original', COUNT(*) FROM articulos
  WHERE product_category_name IS NULL AND product_category_name_english IS NOT NULL
UNION ALL SELECT 'pagos: (order_id, payment_sequential) repetido', COUNT(*)
  FROM (SELECT order_id, payment_sequential FROM pagos
        GROUP BY order_id, payment_sequential HAVING COUNT(*) > 1) AS d
UNION ALL SELECT 'pagos: campo obligatorio vacío', COUNT(*) FROM pagos
  WHERE order_id IS NULL OR order_id = '' OR payment_sequential IS NULL OR payment_type IS NULL
     OR payment_type = '' OR payment_installments IS NULL OR payment_value IS NULL
UNION ALL SELECT 'pagos: payment_sequential <= 0, cuotas < 0 o importe < 0', COUNT(*)
  FROM pagos WHERE payment_sequential <= 0 OR payment_installments < 0 OR payment_value < 0
UNION ALL SELECT 'pagos: sin pedido exportado', COUNT(*) FROM pagos AS py
  WHERE NOT EXISTS (SELECT 1 FROM pedidos AS pe WHERE pe.order_id = py.order_id);
