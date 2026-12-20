# CarryBee Express — assessment assumptions and verification

## Source data
Imported source workbook counts: customers 180; delivery_men 48; orders 700; order_logs 4,052. Dashboard source is the supplied historical assessment dataset, not a live production feed.

## Query assumptions
1. Delivery success = final `Delivery` orders / all orders.
2. Daily return ratio = `Return` orders / all orders on each active `order_delivery_date`; Q1 averages those daily ratios and applies same-city 24h / cross-city 48h SLA thresholds to pickup-to-delivery duration.
3. Q2 uses a rolling seven-day window ending at the latest delivery timestamp and counts customers with more than one delivered order.
4. Q3 parses registered city from the third comma-separated customer address component; comparison trims outer spaces and ignores case.
5. Q4 ranks delivered order counts by delivery city, breaking ties by delivery_man_id; returns at most three riders per city.
6. Q5 tenure ends at the maximum order delivery date; rider return ratio is returned assigned orders / all assigned orders. Requires tenure strictly greater than 30 days and return ratio strictly greater than 20%.
7. Q6 uses the first City Change event per order to report the reason and event-to-final-order timestamp aging. SLA remains pickup-to-final delivery duration; the companion query counts city-change orders whose final status is Return.

## PostgreSQL execution evidence
The six query sections in `assessment.sql` executed successfully against PostgreSQL 16.11 after loading the four source-derived CSV datasets. Loaded row counts: 180, 48, 700, and 4,052. Results: Q1 67.57% success, 28.55% average daily return ratio, 282 SLA breaches; Q2 23 customers; Q3 66 customers; Q4 36 rider-city rows; Q5 32 riders; Q6 111 city-change orders and 26 ultimately returned. These results agreed with independent source-data recomputation.

## Dashboard status
Local dashboard implementation includes total orders, success rate, order-status mix, SLA breach count and share, delivery-person performance, and a newly added top-six delivery-city performance panel. City comparison uses real city aggregates from the local API. Current dashboard screenshots were captured in an isolated browser preview at 390, 768, 1024, 1366, 1440 and 1920px using a copy of the project’s 700-order SQLite data. The source and original project database remain unchanged by the preview run. No horizontal overflow or card overlaps were found; the expanded-rail 1366px toolbar was narrowed to remove a 38px overflow.

The public Looker Studio report was reviewed on 19 December 2026. It includes total orders (700), delivered (473), returned (188), other (39), delivery success rate (67.6%), SLA breaches (282), breach rate (40.29%), City Performance, Rider Performance and Order status mix. Public report: https://datastudio.google.com/reporting/48375009-8a22-4b92-a11c-efbc0f80a337/page/1taFG

## Final verification
The corrected import was run from the submission folder against a fresh PostgreSQL 16 instance. All six query sections ran successfully. Full Q4, Q5 and Q6 outputs are included in `SQL_Results/` and the PDF appendix. The import script uses the `analysis-import/` folder relative to the current working directory.
