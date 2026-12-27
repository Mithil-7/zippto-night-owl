-- @Q1 Delivered orders after cleaning
SELECT count(*) AS delivered_orders FROM orders_clean;

-- @Q2 Net GMV by city since launch
SELECT city, round(sum(gmv)-sum(refund_amount),2) AS net_gmv,
       rank() OVER (ORDER BY sum(gmv)-sum(refund_amount) DESC) AS rnk
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rnk;

-- @Q3 Night share of orders since launch
SELECT round(100.0*avg(is_night::INT),2) AS night_share_pct FROM orders_clean WHERE since_launch;

-- @Q4 AOV (GMV) night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(avg(gmv),2) AS aov
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- @Q5 On-time % night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(100.0*avg(on_time::INT),2) AS on_time_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- @Q6 Contribution margin per order since launch (night includes every store-night)
WITH v AS (SELECT is_night, count(*) n, sum(cm_before_store) cm FROM orders_clean WHERE since_launch GROUP BY 1),
     f AS (SELECT sum(store_cost) cost FROM store_nights)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round((cm - CASE WHEN is_night THEN cost ELSE 0 END)/n,2) AS cm_per_order
FROM v, f ORDER BY 1 DESC;

-- @Q7 Night contribution margin per order by city (worst first)
WITH v AS (SELECT city, count(*) n, sum(cm_before_store) cm FROM orders_clean WHERE since_launch AND is_night GROUP BY 1),
     f AS (SELECT city, sum(store_cost) cost FROM store_nights GROUP BY 1)
SELECT city, round((cm-cost)/n,2) AS night_cm_per_order FROM v JOIN f USING (city) ORDER BY 2;

-- @Q8 Night repeat rate
WITH c AS (SELECT customer_id, count(*) n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (WHERE n>=2) AS repeaters,
       round(100.0*count(*) FILTER (WHERE n>=2)/count(*),2) AS repeat_rate_pct FROM c;

-- @Q9 Refund rate night vs day since launch (refund follows the original order's time)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round(100.0*sum(refund_amount)/sum(gmv),2) AS refund_rate_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- @Q10 Duplicate rows removed
SELECT (SELECT count(*) FROM raw_orders) - (SELECT count(*) FROM dedup_orders) AS duplicate_rows_removed;

-- @Q11 Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- @Q12 Night orders per assigned user since launch
WITH u AS (SELECT experiment_group, count(*) users FROM assignment GROUP BY 1),
     o AS (SELECT experiment_group, count(*) orders FROM orders_clean WHERE since_launch AND is_night GROUP BY 1),
     r AS (SELECT experiment_group, users, orders, orders*1.0/users AS per_user FROM u JOIN o USING (experiment_group))
SELECT experiment_group, users, orders, round(per_user,4) AS night_orders_per_user,
  round(100*(per_user/(SELECT per_user FROM r WHERE experiment_group='control')-1),2) AS lift_pct
FROM r ORDER BY 1;
