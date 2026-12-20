-- CarryBee Express Ltd. - Data Analyst Technical Assessment
-- PostgreSQL dialect; table and column names follow the provided Excel sheets.

-- Q1. Delivery success, average daily return ratio, and SLA breaches
-- Assumption: success = final Delivery / all closed consignments. Daily return ratio
-- = Return / all orders per order_delivery_date, averaged across active dates.
-- SLA age = order_delivery_date - order_pickup_date; same city 24h, otherwise 48h.
WITH order_age AS (
  SELECT o.*, EXTRACT(EPOCH FROM (order_delivery_date-order_pickup_date))/3600.0 AS aging_hours,
         CASE WHEN pickup_city=delivery_city THEN 24.0 ELSE 48.0 END AS sla_hours
  FROM orders o
), daily AS (
  SELECT order_delivery_date::date AS delivery_day, COUNT(*) AS total_orders,
         COUNT(*) FILTER (WHERE order_status='Return') AS returned_orders
  FROM orders GROUP BY order_delivery_date::date
)
SELECT ROUND(100.0*COUNT(*) FILTER (WHERE order_status='Delivery')/NULLIF(COUNT(*),0),2) AS delivery_success_rate_pct,
       (SELECT ROUND(AVG(returned_orders::numeric/NULLIF(total_orders,0))*100,2) FROM daily) AS avg_daily_return_ratio_pct,
       COUNT(*) FILTER (WHERE aging_hours>sla_hours) AS sla_breached_orders
FROM order_age;

-- Q2. Customers receiving >1 delivered order in the last 7 days
-- Assumption: rolling 7x24-hour window ending at max order_delivery_date; only Delivery counts.
WITH data_end AS (SELECT MAX(order_delivery_date) AS max_delivery_date FROM orders), repeated AS (
  SELECT o.customer_id FROM orders o CROSS JOIN data_end d
  WHERE o.order_status='Delivery' AND o.order_delivery_date>d.max_delivery_date-INTERVAL '7 days'
  GROUP BY o.customer_id HAVING COUNT(*)>1
) SELECT COUNT(*) AS customers_with_multiple_deliveries FROM repeated;

-- Q3. Distinct customers with a delivered order outside registered city
-- Address format is area, zone, city; comparison ignores case and outer spaces.
SELECT COUNT(DISTINCT o.customer_id) AS customers_with_city_mismatch
FROM orders o JOIN customers c ON c.id=o.customer_id
WHERE o.order_status='Delivery'
  AND LOWER(BTRIM(SPLIT_PART(c.address,',',3)))<>LOWER(BTRIM(o.delivery_city));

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
