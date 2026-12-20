-- Q5. Tenure >30 days and return ratio >20%
-- Tenure uses max order_delivery_date; return ratio = returns / all assigned closed orders.
WITH data_end AS (SELECT MAX(order_delivery_date)::date AS max_date FROM orders), stats AS (
  SELECT dm.id AS delivery_man_id,dm.name AS delivery_man_name,dm.working_area,
         (d.max_date-dm.joining_date::date) AS tenure_days,COUNT(o.order_id) AS total_orders,
         COUNT(o.order_id) FILTER(WHERE o.order_status='Return') AS returned_orders
  FROM delivery_men dm CROSS JOIN data_end d LEFT JOIN orders o ON o.delivery_man_id=dm.id
  GROUP BY dm.id,dm.name,dm.working_area,dm.joining_date,d.max_date
)
SELECT delivery_man_id,delivery_man_name,working_area,tenure_days,total_orders,returned_orders,
       ROUND(returned_orders::numeric/NULLIF(total_orders,0),4) AS return_ratio
FROM stats WHERE tenure_days>30 AND total_orders>0
  AND returned_orders::numeric/total_orders>0.20 ORDER BY return_ratio DESC,delivery_man_id;
