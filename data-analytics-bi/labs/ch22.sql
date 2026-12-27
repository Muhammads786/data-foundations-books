-- Scorecard: monthly and H1 FY2026 national aggregates, no IDs exported.
CREATE OR REPLACE VIEW bi_marts.mbr_pack_dec2025 AS
WITH periods(period,lo,hi) AS (VALUES
  ('December 2025',DATE '2025-12-01',DATE '2026-01-01'),
  ('H1 FY2026',DATE '2025-07-01',DATE '2026-01-01')
), actual AS (
    SELECT p.period,count(*) AS orders,round(sum(o.completed_goods),2) AS goods,
           round(sum(o.completed_goods)/nullif(count(*),0),2) AS aov
    FROM periods p JOIN bi_semantic.v_orders_kpi o
       ON o.month_start>=p.lo AND o.month_start<p.hi GROUP BY p.period
), target AS (
    SELECT p.period,count(*) AS target_rows,
           sum(t.actual_revenue) AS scoped_actual,
           sum(t.target_revenue) AS target
    FROM periods p JOIN bi_marts.target_variance_monthly t
       ON t.month_start>=p.lo AND t.month_start<p.hi GROUP BY p.period
)
SELECT a.*,t.target_rows,t.scoped_actual,t.target,
       round(t.scoped_actual-t.target,2) AS variance,
       round(100*t.scoped_actual/nullif(t.target,0),2) AS attainment_pct
FROM actual a JOIN target t USING (period);

CREATE OR REPLACE VIEW bi_marts.mbr_q3_plan AS
-- Seasonal-naive scenario: only stores open for all of Jan-Mar 2025
-- and still open at the December 2025 origin. No future store status assumed.
SELECT (date_trunc('month',d.sales_date)+INTERVAL '1 year')::date
           AS forecast_month,
       count(DISTINCT d.store_id) AS stores,
       round(sum(d.goods_revenue),2) AS seasonal_goods
FROM curated.daily_sales d JOIN raw.stores s USING (store_id)
WHERE d.channel='store' AND d.sales_date >= DATE '2025-01-01'
  AND d.sales_date < DATE '2025-04-01'
  AND s.opened_date <= DATE '2025-01-01'
  AND (s.closed_date IS NULL OR s.closed_date > DATE '2025-12-31')
GROUP BY 1;

CREATE OR REPLACE VIEW bi_marts.mbr_january_trailing AS
WITH eligible AS (
    SELECT store_id FROM raw.stores WHERE store_id <> 'S000'
      AND opened_date <= DATE '2025-01-01'
      AND (closed_date IS NULL OR closed_date > DATE '2025-12-31')
), monthly AS (
    SELECT e.store_id, m.month_start,
           coalesce(sum(d.goods_revenue),0) AS goods
    FROM eligible e CROSS JOIN (VALUES (DATE '2025-10-01'),
      (DATE '2025-11-01'),(DATE '2025-12-01')) m(month_start)
    LEFT JOIN curated.daily_sales d ON d.store_id=e.store_id
       AND d.channel='store' AND d.sales_date>=m.month_start
       AND d.sales_date<m.month_start+interval '1 month'
    GROUP BY e.store_id,m.month_start
), forecasts AS (
    SELECT store_id, round(avg(goods),2) AS trailing_goods
    FROM monthly GROUP BY store_id
)
SELECT DATE '2026-01-01' AS forecast_month, count(*) AS stores,
       sum(trailing_goods) AS trailing_goods FROM forecasts;
