-- A reproducible retrospective readiness replay, not live source assurance.
CREATE OR REPLACE VIEW bi_ops.close_readiness_log AS
WITH period AS (
    SELECT order_id, created_at, goods_amount
    FROM clean.orders
    WHERE order_status='completed' AND NOT dq_future_ts
      AND order_ts_local >= TIMESTAMP '2025-12-01'
      AND order_ts_local < TIMESTAMP '2026-01-01'
), cuts AS (
    SELECT * FROM (VALUES
      ('close', TIMESTAMP '2025-12-31 13:00:00'),
      ('plus_7_days', TIMESTAMP '2026-01-07 13:00:00')
    ) v(run_id,cutoff_utc)
), fact AS (
    SELECT order_id, completed_goods FROM bi_semantic.v_orders_kpi
    WHERE month_start=DATE '2025-12-01'
), joined AS (
    SELECT p.order_id AS source_id, f.order_id AS fact_id,
           p.created_at, p.goods_amount, f.completed_goods
    FROM period p FULL JOIN fact f USING (order_id)
), results AS (
    SELECT c.run_id,c.cutoff_utc,
           count(source_id) AS final_source_orders,
           count(source_id) FILTER (WHERE created_at < cutoff_utc)
               AS arrived_orders,
           count(source_id) FILTER (WHERE created_at >= cutoff_utc)
               AS late_orders,
           count(source_id) FILTER (WHERE created_at IS NULL)
               AS unknown_arrival,
           count(*) FILTER (WHERE source_id IS NULL OR fact_id IS NULL
               OR goods_amount IS NULL OR completed_goods IS NULL
               OR abs(goods_amount-completed_goods) >= .005) AS mismatched,
           round(sum(goods_amount) FILTER (WHERE created_at < cutoff_utc),2)
               AS arrived_goods,
           round(sum(goods_amount),2) AS final_goods
    FROM cuts c CROSS JOIN joined GROUP BY c.run_id,c.cutoff_utc
)
SELECT *, (late_orders=0 AND unknown_arrival=0 AND mismatched=0
           AND final_source_orders>0 AND arrived_orders=final_source_orders)
           AS snapshot_ready
FROM results;

CREATE OR REPLACE VIEW bi_ops.variance_alerts AS
SELECT store_id, month_start, actual_revenue, target_revenue,
       dollar_variance, attainment_pct,
       CASE WHEN target_revenue <= 0 THEN 'no_positive_target'
            WHEN attainment_pct < 90 AND dollar_variance <= -1000
                 THEN 'investigate'
            ELSE 'monitor' END AS action
FROM bi_marts.target_variance_monthly
WHERE month_start=DATE '2025-12-01';
