# The 12 answers

Run `sql/01_clean.sql` first (`analysis/run.py` does it).

## Q1. Delivered orders after cleaning

| delivered_orders |
|---|
| 316981 |

```sql
SELECT count(*) AS delivered_orders FROM orders_clean;
```

## Q2. Net GMV by city since launch

| city | net_gmv | rnk |
|---|---|---|
| Bengaluru | 32123771.74 | 1 |
| Mumbai | 29164027.49 | 2 |
| Gurugram | 17017372.66 | 3 |
| Hyderabad | 16815852.52 | 4 |

```sql
SELECT city, round(sum(gmv)-sum(refund_amount),2) AS net_gmv,
       rank() OVER (ORDER BY sum(gmv)-sum(refund_amount) DESC) AS rnk
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rnk;
```

## Q3. Night share of orders since launch

| night_share_pct |
|---|
| 16.89 |

```sql
SELECT round(100.0*avg(is_night::INT),2) AS night_share_pct FROM orders_clean WHERE since_launch;
```

## Q4. AOV (GMV) night vs day since launch

| band | aov |
|---|---|
| night | 475.08 |
| day | 575.3 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(avg(gmv),2) AS aov
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q5. On-time % night vs day since launch

| band | on_time_pct |
|---|---|
| night | 80.31 |
| day | 66.58 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(100.0*avg(on_time::INT),2) AS on_time_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q6. Contribution margin per order since launch (night includes every store-night)

| band | cm_per_order |
|---|---|
| night | -21.52 |
| day | 97.17 |

```sql
WITH v AS (SELECT is_night, count(*) n, sum(cm_before_store) cm FROM orders_clean WHERE since_launch GROUP BY 1),
     f AS (SELECT sum(store_cost) cost FROM store_nights)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round((cm - CASE WHEN is_night THEN cost ELSE 0 END)/n,2) AS cm_per_order
FROM v, f ORDER BY 1 DESC;
```

## Q7. Night contribution margin per order by city (worst first)

| city | night_cm_per_order |
|---|---|
| Hyderabad | -52.14 |
| Gurugram | -50.65 |
| Mumbai | -9.41 |
| Bengaluru | -1.77 |

```sql
WITH v AS (SELECT city, count(*) n, sum(cm_before_store) cm FROM orders_clean WHERE since_launch AND is_night GROUP BY 1),
     f AS (SELECT city, sum(store_cost) cost FROM store_nights GROUP BY 1)
SELECT city, round((cm-cost)/n,2) AS night_cm_per_order FROM v JOIN f USING (city) ORDER BY 2;
```

## Q8. Night repeat rate

| night_customers | repeaters | repeat_rate_pct |
|---|---|---|
| 8968 | 7687 | 85.72 |

```sql
WITH c AS (SELECT customer_id, count(*) n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (WHERE n>=2) AS repeaters,
       round(100.0*count(*) FILTER (WHERE n>=2)/count(*),2) AS repeat_rate_pct FROM c;
```

## Q9. Refund rate night vs day since launch (refund follows the original order's time)

| band | refund_rate_pct |
|---|---|
| night | 2.72 |
| day | 1.81 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round(100.0*sum(refund_amount)/sum(gmv),2) AS refund_rate_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q10. Duplicate rows removed

| duplicate_rows_removed |
|---|
| 3702 |

```sql
SELECT (SELECT count(*) FROM raw_orders) - (SELECT count(*) FROM dedup_orders) AS duplicate_rows_removed;
```

## Q11. Raw rows stamped in UTC

| utc_rows |
|---|
| 102224 |

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

## Q12. Night orders per assigned user since launch

| experiment_group | users | orders | night_orders_per_user | lift_pct |
|---|---|---|---|---|
| control | 20902 | 13589 | 0.6501 | 0.0 |
| free_delivery | 21098 | 15754 | 0.7467 | 14.85 |

```sql
WITH u AS (SELECT experiment_group, count(*) users FROM assignment GROUP BY 1),
     o AS (SELECT experiment_group, count(*) orders FROM orders_clean WHERE since_launch AND is_night GROUP BY 1),
     r AS (SELECT experiment_group, users, orders, orders*1.0/users AS per_user FROM u JOIN o USING (experiment_group))
SELECT experiment_group, users, orders, round(per_user,4) AS night_orders_per_user,
  round(100*(per_user/(SELECT per_user FROM r WHERE experiment_group='control')-1),2) AS lift_pct
FROM r ORDER BY 1;
```
