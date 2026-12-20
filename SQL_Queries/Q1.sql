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
