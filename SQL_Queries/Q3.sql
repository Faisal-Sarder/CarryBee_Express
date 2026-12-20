-- Q3. Distinct customers with a delivered order outside registered city
-- Address format is area, zone, city; comparison ignores case and outer spaces.
SELECT COUNT(DISTINCT o.customer_id) AS customers_with_city_mismatch
FROM orders o JOIN customers c ON c.id=o.customer_id
WHERE o.order_status='Delivery'
  AND LOWER(BTRIM(SPLIT_PART(c.address,',',3)))<>LOWER(BTRIM(o.delivery_city));
