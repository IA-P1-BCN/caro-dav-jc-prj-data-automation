-- Real delivered orders with several items AND several payments (verification step 5).
-- Each table is aggregated on its own. `union_directa_pagos` shows what a forbidden
-- items x payments join would report, to prove the queries count each amount once.
WITH
  articulos AS (__ARTICULOS__),
  pagos     AS (__PAGOS__),
  a AS (SELECT order_id, COUNT(*) AS n_art, SUM(price) AS productos, SUM(freight_value) AS flete
        FROM articulos GROUP BY order_id HAVING COUNT(*) > 1),
  g AS (SELECT order_id, COUNT(*) AS n_pag, SUM(payment_value) AS pagos
        FROM pagos GROUP BY order_id HAVING COUNT(*) > 1)
SELECT a.order_id, a.n_art, a.productos, a.flete, g.n_pag, g.pagos,
       g.pagos * a.n_art AS union_directa_pagos
FROM a JOIN g ON g.order_id = a.order_id
ORDER BY a.order_id
LIMIT 3;
