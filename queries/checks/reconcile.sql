-- Reconciliation (T01): each output against reference values computed directly on the
-- source tables for the SAME population (delivered orders). Exact DECIMAL(10,2)
-- arithmetic, no tolerance: every `diferencia` must be 0.
-- The references are written independently of the queries (IN subquery instead of a join)
-- and each amount is summed on its own table: products, freight and payments never mix.
WITH
  pedidos   AS (__PEDIDOS__),
  articulos AS (__ARTICULOS__),
  pagos     AS (__PAGOS__),
  entregados AS (SELECT order_id FROM orders WHERE order_status = 'delivered'),
  ref AS (
    SELECT
      (SELECT COUNT(*) FROM entregados) AS pedidos,
      (SELECT COUNT(DISTINCT c.customer_unique_id) FROM orders AS o
         JOIN customers AS c ON c.customer_id = o.customer_id
        WHERE o.order_status = 'delivered') AS clientes,
      (SELECT COUNT(*) FROM order_items WHERE order_id IN (SELECT order_id FROM entregados)) AS articulos,
      (SELECT SUM(price) FROM order_items WHERE order_id IN (SELECT order_id FROM entregados)) AS productos,
      (SELECT SUM(freight_value) FROM order_items WHERE order_id IN (SELECT order_id FROM entregados)) AS flete,
      (SELECT COUNT(*) FROM order_payments WHERE order_id IN (SELECT order_id FROM entregados)) AS pagos,
      (SELECT COUNT(DISTINCT order_id) FROM order_payments WHERE order_id IN (SELECT order_id FROM entregados)) AS pedidos_con_pago,
      (SELECT SUM(payment_value) FROM order_payments WHERE order_id IN (SELECT order_id FROM entregados)) AS importe_pagos
  ),
  sal AS (
    SELECT
      (SELECT COUNT(*) FROM pedidos) AS pedidos,
      (SELECT COUNT(DISTINCT customer_unique_id) FROM pedidos) AS clientes,
      (SELECT COUNT(*) FROM articulos) AS articulos,
      (SELECT SUM(price) FROM articulos) AS productos,
      (SELECT SUM(freight_value) FROM articulos) AS flete,
      (SELECT COUNT(*) FROM pagos) AS pagos,
      (SELECT COUNT(DISTINCT order_id) FROM pagos) AS pedidos_con_pago,
      (SELECT SUM(payment_value) FROM pagos) AS importe_pagos
  )
SELECT 'pedidos entregados' AS concepto, sal.pedidos AS salida, ref.pedidos AS origen, sal.pedidos - ref.pedidos AS diferencia FROM sal, ref
UNION ALL SELECT 'clientes únicos (customer_unique_id)', sal.clientes, ref.clientes, sal.clientes - ref.clientes FROM sal, ref
UNION ALL SELECT 'artículos (registros)', sal.articulos, ref.articulos, sal.articulos - ref.articulos FROM sal, ref
UNION ALL SELECT 'importe de productos (SUM price, BRL)', sal.productos, ref.productos, sal.productos - ref.productos FROM sal, ref
UNION ALL SELECT 'flete (SUM freight_value, BRL)', sal.flete, ref.flete, sal.flete - ref.flete FROM sal, ref
UNION ALL SELECT 'pagos (registros)', sal.pagos, ref.pagos, sal.pagos - ref.pagos FROM sal, ref
UNION ALL SELECT 'pedidos con algún pago', sal.pedidos_con_pago, ref.pedidos_con_pago, sal.pedidos_con_pago - ref.pedidos_con_pago FROM sal, ref
UNION ALL SELECT 'importe registrado en pagos (SUM payment_value, BRL)', sal.importe_pagos, ref.importe_pagos, sal.importe_pagos - ref.importe_pagos FROM sal, ref;
