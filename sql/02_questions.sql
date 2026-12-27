-- Q1
SELECT count(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, round(sum(gmv),2) AS gmv, round(sum(refund),2) AS refunds, round(sum(gmv-refund),2) AS net_gmv FROM orders WHERE since_launch GROUP BY 1 ORDER BY net_gmv DESC;
-- Q3
SELECT round(100.0*avg(is_night::INT),2) AS night_share_pct FROM orders WHERE since_launch;
-- Q4
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
SELECT is_night, round(100.0*avg(on_time::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6
SELECT is_night, round(avg(margin),2) AS cm_per_order, round(avg(margin - refund),2) AS cm_if_refunds_deducted FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q7
SELECT city, round(avg(margin),2) AS night_cm_per_order FROM orders WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
-- Q8
SELECT round(100.0*avg((k>=2)::INT),2) AS night_repeat_pct FROM (SELECT customer_id, count(*) AS k FROM orders WHERE since_launch AND is_night GROUP BY 1);
-- Q9
SELECT is_night, round(100.0*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
SELECT (SELECT count(*) FROM typed) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS raw_utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH u AS (SELECT e.customer_id, e.experiment_group AS grp, count(o.order_id) AS k FROM exp e
  LEFT JOIN orders o ON o.customer_id=e.customer_id AND o.is_night AND o.since_launch GROUP BY 1,2),
g AS (SELECT grp, avg(k) AS per_user FROM u GROUP BY 1)
SELECT grp, round(per_user,4) AS night_orders_per_user, round(100*(per_user/(SELECT per_user FROM g WHERE grp='control')-1),2) AS lift_pct FROM g ORDER BY 1;
