-- Independent T10 review query, NOT a production transformation or a second contract.
-- David Lafuente (@davidlafuentem), assisted by OpenCode. Rules: authoritative T01.
-- Caller supplies @t10_start / @t10_end (inclusive dates or NULL), @t10_state (UF or NULL).
WITH selected AS (
  SELECT o.order_id, c.customer_unique_id, c.customer_state AS state, o.order_purchase_timestamp AS purchase,
         o.order_delivered_customer_date AS actual, o.order_estimated_delivery_date AS estimated
  FROM orders o JOIN customers c ON c.customer_id = o.customer_id
  WHERE o.order_status = 'delivered'
    AND (@t10_start IS NULL OR o.order_purchase_timestamp >= @t10_start)
    AND (@t10_end IS NULL OR o.order_purchase_timestamp < DATE_ADD(@t10_end, INTERVAL 1 DAY))
    AND (@t10_state IS NULL OR c.customer_state = @t10_state)
), people AS (
  SELECT customer_unique_id, COUNT(*) AS purchases FROM selected GROUP BY customer_unique_id
), eligible AS (
  SELECT * FROM selected WHERE actual IS NOT NULL AND estimated IS NOT NULL
    AND actual >= purchase AND DATE(estimated) >= DATE(purchase)
), geography AS (
  SELECT s.state, SUM(p.payment_value) AS amount
  FROM selected s JOIN order_payments p ON p.order_id = s.order_id GROUP BY s.state
), monthly AS (
  SELECT DATE_FORMAT(purchase, '%Y-%m') AS month, COUNT(*) AS n FROM selected GROUP BY month
), sellers_top AS (
  SELECT i.seller_id AS seller, SUM(i.price) AS amount,
         ROW_NUMBER() OVER (ORDER BY SUM(i.price) DESC, i.seller_id COLLATE utf8mb4_bin) AS position
  FROM selected s JOIN order_items i ON i.order_id = s.order_id
  GROUP BY i.seller_id ORDER BY position LIMIT 10
), categories_top AS (
  SELECT p.product_category_name AS original,
         COALESCE(t.product_category_name_english, p.product_category_name, 'Sin categoría') AS label,
         SUM(i.price) AS amount,
         ROW_NUMBER() OVER (ORDER BY SUM(i.price) DESC, p.product_category_name IS NULL,
                                    p.product_category_name COLLATE utf8mb4_bin) AS position
  FROM selected s JOIN order_items i ON i.order_id = s.order_id
  LEFT JOIN products p ON p.product_id = i.product_id
  LEFT JOIN categoria_traduccion t ON t.product_category_name = p.product_category_name
  GROUP BY p.product_category_name, t.product_category_name_english
  ORDER BY position LIMIT 10
)
SELECT (SELECT COUNT(*) FROM selected), (SELECT COUNT(*) FROM people),
  ROUND(100.00 * (SELECT COUNT(*) FROM people WHERE purchases >= 2)
        / NULLIF((SELECT COUNT(*) FROM people), 0), 2),
  (SELECT SUM(p.payment_value) FROM order_payments p JOIN selected s ON s.order_id = p.order_id),
  ROUND(100.00 * (SELECT COUNT(*) FROM eligible WHERE DATE(actual) > DATE(estimated))
        / NULLIF((SELECT COUNT(*) FROM eligible), 0), 2),
  JSON_OBJECT(
    'people', JSON_OBJECT('Una compra', (SELECT COUNT(*) FROM people WHERE purchases=1),
                         'Dos o más', (SELECT COUNT(*) FROM people WHERE purchases>=2)),
    'states', (SELECT JSON_ARRAYAGG(JSON_ARRAY(state, CAST(amount AS CHAR))) FROM geography),
    'months', (SELECT JSON_ARRAYAGG(JSON_ARRAY(month, n)) FROM monthly),
    'calendar', JSON_ARRAY(
      COALESCE(DATE_FORMAT(@t10_start, '%Y-%m'),
        (SELECT DATE_FORMAT(MIN(order_purchase_timestamp), '%Y-%m') FROM orders WHERE order_status='delivered')),
      COALESCE(DATE_FORMAT(@t10_end, '%Y-%m'),
        (SELECT DATE_FORMAT(MAX(order_purchase_timestamp), '%Y-%m') FROM orders WHERE order_status='delivered'))),
    'sellers', (SELECT JSON_ARRAYAGG(JSON_ARRAY(SHA2(seller, 256), CAST(amount AS CHAR), position)) FROM sellers_top),
    'categories', (SELECT JSON_ARRAYAGG(JSON_ARRAY(label, CAST(amount AS CHAR), position)) FROM categories_top)
  );
