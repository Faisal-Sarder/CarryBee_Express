-- Q6. City Change cases; first event reason and case aging to final order date
-- SLA breach still measures full pickup-to-final duration. Multiple changes: first event shown.
WITH city_change AS (
  SELECT DISTINCT ON(order_id) order_id, BTRIM(SPLIT_PART(description,'Reason: ',2)) AS city_change_reason,
         log_creation_time AS change_time
  FROM order_logs WHERE description ILIKE '%City Change processed%'
  ORDER BY order_id,log_creation_time ASC
), ages AS (
  SELECT o.order_id,c.city_change_reason,o.order_status AS final_status,
         EXTRACT(EPOCH FROM(o.order_delivery_date-c.change_time))/3600.0 AS case_hours,
         EXTRACT(EPOCH FROM(o.order_delivery_date-o.order_pickup_date))/3600.0 AS order_hours,
         CASE WHEN o.pickup_city=o.delivery_city THEN 24.0 ELSE 48.0 END AS sla_hours
  FROM city_change c JOIN orders o ON o.order_id=c.order_id
)
SELECT order_id,city_change_reason,final_status,ROUND(case_hours,2) AS aging_hours,
       (order_hours>sla_hours) AS sla_breached FROM ages ORDER BY order_id;

-- Q6 supporting count: city-change orders ultimately returned
WITH city_change_orders AS (SELECT DISTINCT order_id FROM order_logs WHERE description ILIKE '%City Change processed%')
SELECT COUNT(DISTINCT o.order_id) AS city_change_orders_returned
FROM city_change_orders c JOIN orders o ON o.order_id=c.order_id WHERE o.order_status='Return';
