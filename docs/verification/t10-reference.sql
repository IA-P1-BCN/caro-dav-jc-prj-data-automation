-- Independent T10 review query, NOT a production transformation or a second contract.
-- David Lafuente (@davidlafuentem), assisted by OpenCode. Rules: authoritative T01.
-- Caller supplies @t10_start / @t10_end (inclusive dates or NULL), @t10_state (UF or NULL).
WITH selected AS (
  SELECT o.order_id, c.customer_unique_id, o.order_purchase_timestamp AS purchase,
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
)
SELECT (SELECT COUNT(*) FROM selected), (SELECT COUNT(*) FROM people),
  ROUND(100.00 * (SELECT COUNT(*) FROM people WHERE purchases >= 2)
        / NULLIF((SELECT COUNT(*) FROM people), 0), 2),
  (SELECT SUM(p.payment_value) FROM order_payments p JOIN selected s ON s.order_id = p.order_id),
  ROUND(100.00 * (SELECT COUNT(*) FROM eligible WHERE DATE(actual) > DATE(estimated))
        / NULLIF((SELECT COUNT(*) FROM eligible), 0), 2);
