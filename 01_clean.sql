-- Cleaning. Input: data/raw/*.csv
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv_auto('data/raw/orders.csv', types={'created_at':'VARCHAR'});
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv_auto('data/raw/stores.csv');
CREATE OR REPLACE TABLE exp AS SELECT * FROM read_csv_auto('data/raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider AS SELECT * FROM read_csv_auto('data/raw/cost_rider_by_hour.csv');

-- 1. legacy_pos stamps UTC (ISO 'Z'), app stamps IST. Convert all to IST.
CREATE OR REPLACE TABLE typed AS
SELECT * EXCLUDE (city, created_at),
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP)
    + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts_ist
FROM raw;

-- 2. duplicates: same order_id + status (copies differ only in city spelling / time format)
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM typed QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system) = 1;

-- 3. drop test orders (customer C_TEST_QA)
CREATE OR REPLACE TABLE clean AS SELECT * FROM dedup WHERE NOT is_test;

-- 4. refunds are negative rows with id '<order_id>-R': attach to the original order
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund FROM clean WHERE status='REFUNDED' GROUP BY 1;

-- 5. one row per delivered order with margin parts
CREATE OR REPLACE TABLE orders AS
WITH d AS (
  SELECT c.order_id, c.customer_id, c.store_id, c.city, c.ts_ist, hour(c.ts_ist) AS hr,
    hour(c.ts_ist) < 4 AS is_night, c.ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
    date_trunc('week', c.ts_ist)::DATE AS week, e.experiment_group AS grp,
    c.gmv, c.discount, c.delivery_fee, coalesce(r.refund,0) AS refund,
    (c.delivered_minutes <= c.promised_minutes) AS on_time, rc.rider_cost_per_order AS rider_cost
  FROM clean c LEFT JOIN refunds r USING (order_id)
  LEFT JOIN exp e USING (customer_id) LEFT JOIN rider rc ON rc.hour = hour(c.ts_ist)
  WHERE c.status='DELIVERED'),
-- night store cost: every night-enabled store x every night since launch (empty nights included),
-- spread over that store's night orders of the same week
cost AS (SELECT store_id, week, 2300.0*count(*) AS store_week_cost FROM
  (SELECT s.store_id, date_trunc('week', n)::DATE AS week FROM stores s,
   (SELECT unnest(generate_series(TIMESTAMP '2026-09-28', (SELECT date_trunc('day',max(ts_ist)) FROM d), INTERVAL 1 DAY)) AS n)
   WHERE s.night_enabled) GROUP BY 1,2),
n AS (SELECT store_id, week, count(*) AS k FROM d WHERE is_night AND since_launch GROUP BY 1,2)
SELECT d.*, 0.22*(gmv-discount)+delivery_fee AS net_revenue, 7.0 AS packaging,
  CASE WHEN is_night AND since_launch THEN cost.store_week_cost/n.k ELSE 0 END AS store_cost,
  0.22*(gmv-discount)+delivery_fee - rider_cost - 7.0
   - CASE WHEN is_night AND since_launch THEN cost.store_week_cost/n.k ELSE 0 END AS margin
FROM d LEFT JOIN cost USING (store_id, week) LEFT JOIN n USING (store_id, week);
