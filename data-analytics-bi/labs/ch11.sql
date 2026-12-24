-- Run only against the pinned SCT practice database. Foundation schemas
-- are read-only inputs. The two output views live in bi_marts.
CREATE SCHEMA IF NOT EXISTS bi_marts;

CREATE OR REPLACE VIEW bi_marts.kpi_bridge_monthly AS
WITH months AS (
    SELECT date_trunc('month', d)::date AS month_start
    FROM generate_series(
        DATE '2024-12-01', DATE '2025-12-01', INTERVAL '1 month'
    ) AS spine(d)
),
channels(channel) AS (VALUES ('store'), ('web'), ('app')),
actuals AS (
    SELECT date_trunc('month', order_ts_local)::date AS month_start,
           channel, count(*) AS orders, sum(goods_amount)::numeric AS goods
    FROM clean.orders
    WHERE order_status = 'completed' AND NOT dq_future_ts
      AND order_ts_local >= TIMESTAMP '2024-12-01'
      AND order_ts_local < TIMESTAMP '2026-01-01'
    GROUP BY 1, 2
),
series AS (
    SELECT m.month_start, c.channel, coalesce(a.orders, 0) AS orders,
           coalesce(a.goods, 0) AS goods
    FROM months m CROSS JOIN channels c
    LEFT JOIN actuals a USING (month_start, channel)
),
totals AS (
    SELECT month_start, sum(orders)::bigint AS orders, sum(goods) AS goods
    FROM series GROUP BY month_start
),
paired AS (
    SELECT b.month_start, b.channel,
           a.orders AS n0, a.goods AS r0, b.orders AS n1, b.goods AS r1,
           t0.orders AS all_n0, t1.orders AS all_n1,
           t0.goods AS all_r0, t1.goods AS all_r1
    FROM series b
    JOIN series a ON a.channel = b.channel
      AND a.month_start = (b.month_start - INTERVAL '1 month')::date
    JOIN totals t0 ON t0.month_start = a.month_start
    JOIN totals t1 ON t1.month_start = b.month_start
)
SELECT *
FROM paired;

CREATE OR REPLACE VIEW bi_marts.same_store_growth AS
WITH periods(period, lo, hi) AS (
    VALUES (2024, DATE '2024-01-01', DATE '2024-12-31'),
           (2025, DATE '2025-01-01', DATE '2025-12-31')
),
actuals AS (
    SELECT extract(year FROM order_ts_local)::integer AS period,
           store_id, sum(goods_amount)::numeric AS goods
    FROM clean.orders
    WHERE channel = 'store' AND order_status = 'completed' AND NOT dq_future_ts
      AND order_ts_local >= TIMESTAMP '2024-01-01'
      AND order_ts_local < TIMESTAMP '2026-01-01'
    GROUP BY 1, 2
),
store_period AS (
    SELECT s.store_id, p.period, coalesce(a.goods, 0) AS goods,
           s.opened_date::date <= p.lo
             AND (s.closed_date IS NULL OR s.closed_date::date >= p.hi) AS full_period
    FROM raw.stores s CROSS JOIN periods p
    LEFT JOIN actuals a ON a.store_id = s.store_id AND a.period = p.period
    WHERE s.store_id <> 'S000'
)
SELECT store_id, bool_and(full_period) IS TRUE AS comparable,
       max(goods) FILTER (WHERE period = 2024) AS goods_2024,
       max(goods) FILTER (WHERE period = 2025) AS goods_2025
FROM store_period
GROUP BY store_id;
