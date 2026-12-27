-- DuckDB. Builds cleaned tables from the raw CSVs in {raw}.
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('{raw}/orders.csv', header=true,
  columns={'order_id':'VARCHAR','customer_id':'VARCHAR','store_id':'VARCHAR','rider_id':'VARCHAR','city':'VARCHAR',
  'created_at':'VARCHAR','source_system':'VARCHAR','status':'VARCHAR','gmv':'DOUBLE','discount':'DOUBLE',
  'delivery_fee':'DOUBLE','promo_code':'VARCHAR','promised_minutes':'INTEGER','delivered_minutes':'DOUBLE','is_test':'BOOLEAN'});

-- Step 1: UTC (suffix Z) -> IST (+5:30), and standard city names
CREATE OR REPLACE TABLE std_orders AS
SELECT * EXCLUDE (city, created_at),
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP)
    + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts_ist
FROM raw_orders;

-- Step 2: one row per order_id (refund rows carry their own '-R' id, so they survive)
CREATE OR REPLACE TABLE dedup_orders AS
SELECT * FROM std_orders
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system, ts_ist) = 1;

-- Step 3: drop test orders
CREATE OR REPLACE TABLE valid_rows AS
SELECT * FROM dedup_orders WHERE NOT is_test AND customer_id <> 'C_TEST_QA';

CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund_amount
FROM valid_rows WHERE status='REFUNDED' GROUP BY 1;

CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('{raw}/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('{raw}/stores.csv');
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('{raw}/customers.csv');
CREATE OR REPLACE TABLE assignment AS SELECT * FROM read_csv('{raw}/experiment_assignment.csv');

-- Step 4: delivered orders with refunds, flags and per-order contribution (before night store cost)
CREATE OR REPLACE TABLE orders_clean AS
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.ts_ist, o.gmv, o.discount, o.delivery_fee, o.promo_code,
  o.promised_minutes, o.delivered_minutes,
  coalesce(r.refund_amount,0) AS refund_amount,
  hour(o.ts_ist) AS hour_ist,
  hour(o.ts_ist) < 4 AS is_night,
  o.ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
  CAST(date_diff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE))//7 + 1 AS INTEGER) AS week,
  (o.delivered_minutes <= o.promised_minutes) AS on_time,
  0.22*(o.gmv-o.discount) + o.delivery_fee AS net_revenue,
  rc.rider_cost_per_order AS rider_cost,
  7.0 AS packaging_cost,
  0.22*(o.gmv-o.discount) + o.delivery_fee - rc.rider_cost_per_order - 7.0 AS cm_before_store,
  a.experiment_group
FROM valid_rows o
LEFT JOIN refunds r USING (order_id)
LEFT JOIN rider_cost rc ON rc.hour = hour(o.ts_ist)
LEFT JOIN assignment a USING (customer_id)
WHERE o.status='DELIVERED';

-- Every night-enabled store x every night since launch, including nights with no orders
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, d.night, 2300.0 AS store_cost, count(o.order_id) AS orders
FROM stores s
CROSS JOIN (SELECT CAST(range AS DATE) AS night FROM range(DATE '2026-09-28',
   (SELECT max(CAST(ts_ist AS DATE)) + 1 FROM orders_clean), INTERVAL 1 DAY)) d
LEFT JOIN orders_clean o ON o.store_id=s.store_id AND CAST(o.ts_ist AS DATE)=d.night AND o.is_night
WHERE s.night_enabled
GROUP BY 1,2,3;
