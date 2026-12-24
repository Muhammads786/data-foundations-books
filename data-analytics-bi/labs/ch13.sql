CREATE SCHEMA IF NOT EXISTS bi_marts;

CREATE OR REPLACE VIEW bi_marts.forecast_baselines AS
WITH months AS (
    SELECT d::date AS month_start,
           (d + interval '1 month - 1 day')::date AS month_end
    FROM generate_series(DATE '2024-01-01', DATE '2025-12-01',
                         INTERVAL '1 month') AS g(d)
), actual AS (
    SELECT date_trunc('month', sales_date)::date AS month_start,
           store_id, sum(goods_revenue)::numeric AS actual
    FROM curated.daily_sales WHERE channel = 'store'
    GROUP BY 1, 2
), spine AS (
    SELECT s.store_id, m.month_start,
           CASE WHEN s.opened_date <= m.month_start
                 AND (s.closed_date IS NULL OR s.closed_date >= m.month_end)
                THEN coalesce(a.actual, 0) END AS actual
    FROM raw.stores s CROSS JOIN months m
    LEFT JOIN actual a ON a.store_id = s.store_id AND a.month_start = m.month_start
    WHERE s.store_id <> 'S000'
), history AS (
    SELECT *, lag(actual, 12) OVER w AS seasonal,
           lag(actual, 1) OVER w AS p1, lag(actual, 2) OVER w AS p2,
           lag(actual, 3) OVER w AS p3, lag(actual, 13) OVER w AS y1,
           lag(actual, 14) OVER w AS y2, lag(actual, 15) OVER w AS y3
    FROM spine WINDOW w AS (PARTITION BY store_id ORDER BY month_start)
)
SELECT h.store_id, h.month_start, h.actual, h.seasonal AS seasonal_naive,
       round((p1 + p2 + p3) / 3, 2) AS trailing_mean,
       round(seasonal * (p1 + p2 + p3) / nullif(y1 + y2 + y3, 0), 2) AS yoy_scaled,
       t.target_goods_revenue AS target
FROM history h
JOIN bi_ref.store_monthly_targets t USING (store_id, month_start)
WHERE h.month_start >= DATE '2025-04-01'
  AND h.actual IS NOT NULL AND seasonal IS NOT NULL
  AND p1 IS NOT NULL AND p2 IS NOT NULL AND p3 IS NOT NULL
  AND y1 IS NOT NULL AND y2 IS NOT NULL AND y3 IS NOT NULL
  AND y1 + y2 + y3 > 0;

CREATE OR REPLACE VIEW bi_marts.forecast_backtest AS
SELECT f.method, count(*) AS forecast_rows,
       count(*) FILTER (WHERE b.actual <> 0) AS mape_rows,
       round(avg(abs(f.prediction - b.actual)), 2) AS mae_aud,
       round(avg(f.prediction - b.actual), 2) AS bias_aud,
       round(100 * avg(abs(f.prediction - b.actual) / nullif(abs(b.actual), 0)), 2)
           AS mape_pct
FROM bi_marts.forecast_baselines b
CROSS JOIN LATERAL (VALUES ('seasonal_naive', b.seasonal_naive),
                           ('trailing_mean', b.trailing_mean),
                           ('yoy_scaled', b.yoy_scaled),
                           ('target_benchmark', b.target)) f(method, prediction)
GROUP BY f.method;

