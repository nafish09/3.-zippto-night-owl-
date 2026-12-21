-- Q1 Delivered orders
SELECT COUNT(*) AS delivered_orders FROM orders_clean;
-- Q2 Net GMV by city
SELECT city, ROUND(SUM(net_gmv),2) AS net_gmv_inr
FROM launch_orders GROUP BY city ORDER BY net_gmv_inr DESC;
-- Q3 Night share
SELECT ROUND(100.0*AVG(CASE WHEN band='Night' THEN 1.0 ELSE 0.0 END),4) AS night_share_pct
FROM launch_orders;
-- Q4 AOV
SELECT band,ROUND(AVG(gmv),2) AS aov_inr FROM launch_orders GROUP BY band;
-- Q5 On-time
SELECT band,ROUND(100.0*AVG(on_time),4) AS on_time_pct FROM launch_orders GROUP BY band;
-- Q6 CM per order
SELECT band,ROUND((SUM(variable_cm)-SUM(fixed_cost))/SUM(orders),2) AS cm_per_order_inr
FROM city_band_margin GROUP BY band;
-- Q7 Worst night city
SELECT city,ROUND((variable_cm-fixed_cost)/orders,2) AS cm_per_order_inr
FROM city_band_margin WHERE band='Night'
ORDER BY (variable_cm-fixed_cost)/orders LIMIT 1;
-- Q8 Night repeat
WITH customer_counts AS (
 SELECT customer_id,COUNT(*) AS n FROM launch_orders WHERE band='Night' GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers,SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END) AS repeat_customers,
ROUND(100.0*AVG(CASE WHEN n>=2 THEN 1.0 ELSE 0.0 END),4) AS repeat_pct
FROM customer_counts;
-- Q9 Refund rates
SELECT band, ROUND(100.0*SUM(refund_gmv)/SUM(gmv),4) AS refund_pct
FROM launch_orders GROUP BY band;
-- Q10 Duplicate rows
SELECT duplicate_order_rows FROM audit;
-- Q11 Raw UTC rows
SELECT raw_utc_rows FROM audit;
-- Q12 Experiment frequency and lift, intent-to-treat
WITH counts AS (
 SELECT a.experiment_group,COUNT(DISTINCT a.customer_id) AS assigned_users,
        COUNT(o.order_id) AS night_orders,1.0*COUNT(o.order_id)/COUNT(DISTINCT a.customer_id) AS frequency
 FROM assignment a LEFT JOIN launch_orders o
 ON a.customer_id=o.customer_id AND o.band='Night'
 GROUP BY a.experiment_group
),
wide AS (
 SELECT MAX(CASE WHEN experiment_group='free_delivery' THEN assigned_users END) AS free_users,
 MAX(CASE WHEN experiment_group='control' THEN assigned_users END) AS control_users,
 MAX(CASE WHEN experiment_group='free_delivery' THEN night_orders END) AS free_night_orders,
 MAX(CASE WHEN experiment_group='control' THEN night_orders END) AS control_night_orders,
 MAX(CASE WHEN experiment_group='free_delivery' THEN frequency END) AS free_frequency,
 MAX(CASE WHEN experiment_group='control' THEN frequency END) AS control_frequency
 FROM counts
)
SELECT free_users,control_users,free_night_orders,control_night_orders,
ROUND(free_frequency,6) AS free_night_orders_per_user,
ROUND(control_frequency,6) AS control_night_orders_per_user,
ROUND(100.0*(free_frequency/control_frequency-1),4) AS lift_pct FROM wide;
