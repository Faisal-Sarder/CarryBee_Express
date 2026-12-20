-- Q4. Top three delivery men per delivery city by delivered order count
WITH delivered_counts AS (
  SELECT o.delivery_city, dm.id AS delivery_man_id, dm.name AS delivery_man_name, COUNT(*) AS delivered_orders
  FROM orders o JOIN delivery_men dm ON dm.id=o.delivery_man_id
  WHERE o.order_status='Delivery' GROUP BY o.delivery_city,dm.id,dm.name
), ranked AS (
  SELECT *, ROW_NUMBER() OVER(PARTITION BY delivery_city ORDER BY delivered_orders DESC,delivery_man_id) AS city_rank
  FROM delivered_counts
)
SELECT delivery_city,city_rank,delivery_man_id,delivery_man_name,delivered_orders
FROM ranked WHERE city_rank<=3 ORDER BY delivery_city,city_rank;
