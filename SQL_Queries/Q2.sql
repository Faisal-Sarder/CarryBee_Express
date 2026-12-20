-- Q2. Customers receiving >1 delivered order in the last 7 days
-- Assumption: rolling 7x24-hour window ending at max order_delivery_date; only Delivery counts.
WITH data_end AS (SELECT MAX(order_delivery_date) AS max_delivery_date FROM orders), repeated AS (
  SELECT o.customer_id FROM orders o CROSS JOIN data_end d
  WHERE o.order_status='Delivery' AND o.order_delivery_date>d.max_delivery_date-INTERVAL '7 days'
  GROUP BY o.customer_id HAVING COUNT(*)>1
) SELECT COUNT(*) AS customers_with_multiple_deliveries FROM repeated;
