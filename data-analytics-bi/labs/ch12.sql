CREATE SCHEMA IF NOT EXISTS bi_marts;

CREATE OR REPLACE VIEW bi_marts.anomaly_triage_log AS
WITH pos AS (
    SELECT date_trunc('month', order_ts_local)::date AS month_start,
           'pos_arrival'::text AS check_name, 'store'::text AS segment,
           count(*) AS inspected,
           count(*) FILTER (
               WHERE created_at - (order_instant AT TIME ZONE 'UTC')
                     > interval '24 hours'
           ) AS flagged,
           count(*) FILTER (
               WHERE created_at IS NULL OR order_instant IS NULL
           ) AS unavailable
    FROM clean.orders
    WHERE channel = 'store' AND order_status = 'completed'
      AND NOT dq_future_ts AND order_ts_local >= DATE '2025-01-01'
      AND order_ts_local < DATE '2026-01-01'
    GROUP BY 1
), raw_app AS (
    SELECT DISTINCT ON (event->>'event_id')
           (event->>'event_ts')::timestamptz AT TIME ZONE 'UTC' AS observed,
           event->>'schema_version' AS version,
           event->'properties'->>'product_id' AS old_id,
           event->'properties'->>'item_id' AS new_id
    FROM raw.web_events
    WHERE event->>'event_id' IS NOT NULL
      AND event->>'event_type' = 'product_view'
      AND event->'device'->>'type' = 'mobile_app'
    ORDER BY event->>'event_id', loaded_at NULLS LAST, event::text
), app AS (
    SELECT date_trunc('month', observed)::date AS month_start,
           'app_old_key' AS check_name, coalesce(version, 'unknown') AS segment,
           count(*) AS inspected,
           count(*) FILTER (WHERE old_id IS NULL AND new_id IS NOT NULL) AS flagged,
           count(*) FILTER (WHERE old_id IS NULL AND new_id IS NULL) AS unavailable
    FROM raw_app
    WHERE observed >= DATE '2025-03-01' AND observed < DATE '2025-05-01'
    GROUP BY 1, 3
), delivery AS (
    SELECT date_trunc('month', dispatched_ts)::date AS month_start,
           'delivery_inversion' AS check_name,
           coalesce(carrier, 'unknown') AS segment,
           count(*) AS inspected,
           count(*) FILTER (WHERE delivered_ts < dispatched_ts) AS flagged,
           count(*) FILTER (WHERE delivered_ts IS NULL) AS unavailable
    FROM raw.deliveries
    WHERE dispatched_ts >= DATE '2025-01-01'
      AND dispatched_ts < DATE '2026-01-01'
    GROUP BY 1, 3
)
SELECT * FROM pos
UNION ALL SELECT * FROM app
UNION ALL SELECT * FROM delivery;

