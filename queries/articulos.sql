-- articulos.csv (T01, "Item dataset contract"): one row per (order_id, order_item_id)
-- of a delivered order. Columns in contract order, native MySQL types.
-- Joins are N:1 on primary keys (orders, products, categoria_traduccion), so they never
-- multiply items. No join with payments: amounts are summed per table, never combined.
-- Missing category or translation stays NULL (the dashboard shows "Sin categoría" or the
-- Portuguese name), and the item and its amounts are always kept.
SELECT
  i.order_id,
  i.order_item_id,
  i.product_id,
  i.seller_id,
  p.product_category_name,
  t.product_category_name_english,
  i.price,
  i.freight_value
FROM order_items AS i
JOIN orders AS o ON o.order_id = i.order_id
LEFT JOIN products AS p ON p.product_id = i.product_id
LEFT JOIN categoria_traduccion AS t ON t.product_category_name = p.product_category_name
WHERE o.order_status = 'delivered'
ORDER BY i.order_id, i.order_item_id;
