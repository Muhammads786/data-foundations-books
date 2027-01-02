-- National analyst dashboard, not a restricted store extract.
CREATE OR REPLACE VIEW bi_marts.exec_dashboard_feed AS
WITH sales AS (
    SELECT month_start, sum(n1)::bigint AS orders, sum(r1) AS goods
    FROM bi_marts.kpi_bridge_monthly GROUP BY month_start
), prior_year AS (
    SELECT (month_start + INTERVAL '1 year')::date AS month_start,
           round(sum(completed_goods),2) AS prior_year_goods
    FROM bi_semantic.v_orders_kpi
    WHERE month_start BETWEEN DATE '2024-01-01' AND DATE '2024-12-01'
    GROUP BY 1
), targets AS (
    SELECT month_start, count(*)::bigint AS target_rows,
           sum(actual_revenue) AS scoped_actual,
           sum(target_revenue) AS scoped_target
    FROM bi_marts.target_variance_monthly GROUP BY month_start
)
SELECT s.*, p.prior_year_goods, round(goods / nullif(orders,0),2) AS aov,
       round(100*(goods-prior_year_goods)/nullif(prior_year_goods,0),2)
           AS yoy_pct,
       t.target_rows, t.scoped_actual, t.scoped_target,
       round(100*t.scoped_actual/nullif(t.scoped_target,0),2)
           AS scoped_attainment_pct
FROM sales s LEFT JOIN prior_year p USING (month_start)
LEFT JOIN targets t USING (month_start);

-- Replay an explicitly historical telemetry window, not live status.
CREATE OR REPLACE VIEW bi_marts.ops_dashboard_feed AS
WITH expected AS (
    SELECT d.device_id, d.store_id, d.target_temp_c, t AS reading_ts
    FROM raw.devices d
    CROSS JOIN generate_series(
        TIMESTAMPTZ '2025-10-01 00:00:00+00',
        TIMESTAMPTZ '2025-11-29 23:45:00+00',
        INTERVAL '15 minutes') t
    WHERE d.device_type = 'freezer'
), classified AS (
    SELECT e.*,
           CASE WHEN r.reading_ts IS NULL THEN 'missing'
                WHEN r.received_ts IS NULL OR
                     r.received_ts >= TIMESTAMPTZ '2025-12-01 00:00:00+00'
                    THEN 'not_available_at_cutoff'
                WHEN r.temp_c IS NULL THEN 'invalid'
                WHEN r.temp_c > e.target_temp_c + 5 THEN 'warm'
                ELSE 'within_demo_band' END AS reading_state
    FROM expected e LEFT JOIN clean.sensor_readings r
        USING (device_id, reading_ts)
)
SELECT device_id, store_id, target_temp_c,
       count(*) AS expected_slots,
       count(*) FILTER (WHERE reading_state='missing') AS missing_slots,
       count(*) FILTER (WHERE reading_state='invalid') AS invalid_slots,
       count(*) FILTER (WHERE reading_state='not_available_at_cutoff')
           AS late_slots,
       count(*) FILTER (WHERE reading_state='warm') AS warm_slots,
       count(*) FILTER (WHERE reading_state='within_demo_band')
           AS within_slots
FROM classified GROUP BY device_id, store_id, target_temp_c;

CREATE OR REPLACE VIEW bi_ops.dashboard_qa_reconciliation AS
WITH truth AS (
    SELECT month_start, count(*)::bigint AS orders,
           round(sum(completed_goods),2) AS goods
    FROM bi_semantic.v_orders_kpi GROUP BY month_start
), dash AS (
    SELECT * FROM bi_marts.exec_dashboard_feed
)
SELECT coalesce(d.month_start,t.month_start) AS month_start,
       d.orders AS dashboard_orders, t.orders AS source_orders,
       d.goods AS dashboard_goods, t.goods AS source_goods,
       CASE WHEN d.month_start IS NULL OR t.month_start IS NULL
                 THEN false
            ELSE d.orders=t.orders AND d.goods=t.goods END AS sales_ok
FROM dash d FULL JOIN (
    SELECT * FROM truth WHERE month_start BETWEEN
        DATE '2025-01-01' AND DATE '2025-12-01'
) t USING (month_start);
