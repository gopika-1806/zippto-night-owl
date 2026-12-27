"""What if the Rs 25 night fee is restored? Assumes order volume stays as is (control-like basket)."""
import duckdb
q = """WITH n AS (SELECT city, margin, margin+store_cost AS var, store_cost, delivery_fee, store_id FROM 'data/orders_clean.parquet' WHERE since_launch AND is_night)
SELECT coalesce(city,'ALL') AS city, count(*) AS night_orders, round(count(*)/(count(DISTINCT store_id)*56.0),1) AS orders_per_store_night,
 round(avg(margin),2) AS cm_now, round(avg(margin+25-delivery_fee),2) AS cm_all_pay_fee,
 round(sum(margin)) AS loss_now, round(sum(margin+25-delivery_fee)) AS total_all_pay_fee,
 round(2300/avg(var+25-delivery_fee),1) AS breakeven_orders_per_store_night
FROM n GROUP BY ROLLUP(city) ORDER BY city"""
df = duckdb.sql(q).df(); print(df.to_string(index=False)); df.to_csv('data/scenarios.csv', index=False)
