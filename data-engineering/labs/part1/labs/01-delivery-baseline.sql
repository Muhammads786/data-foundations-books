-- Chapter 1: A recent arrival is not evidence that every store arrived.
-- Read-only inputs: DF1 clean.orders and raw.stores. Writes are local to de_ops.
SET TIME ZONE 'UTC';
CREATE TABLE IF NOT EXISTS de_ops.expected_slice (
    business_date date NOT NULL,
    store_id text NOT NULL,
    PRIMARY KEY (business_date, store_id)
);
-- This frozen training manifest describes the slices promised by the source.
-- It is deliberately not derived from the delivery being checked.
INSERT INTO de_ops.expected_slice VALUES
    ('2025-11-04','S000'), ('2025-11-04','S002'),
    ('2025-11-04','S003'), ('2025-11-04','S004'),
    ('2025-11-04','S006'), ('2025-11-04','S008'),
    ('2025-11-04','S009'), ('2025-11-04','S010')
ON CONFLICT DO NOTHING;

CREATE OR REPLACE VIEW de_ops.delivery_baseline AS
WITH scenarios(scenario, omitted_store) AS (
    VALUES ('reference', NULL::text), ('missing_slice', 'S003')
),
received AS (
    SELECT sc.scenario, o.store_id, count(*) AS delivered_orders,
           max(o.created_at) AS latest_source_recorded_at
    FROM scenarios sc
    JOIN clean.orders o ON o.store_id IS DISTINCT FROM sc.omitted_store
    WHERE o.order_ts_local >= timestamp '2025-11-04 00:00'
      AND o.order_ts_local <  timestamp '2025-11-05 00:00'
      AND o.created_at < timestamp '2025-11-05 00:00'
    GROUP BY sc.scenario, o.store_id
)
SELECT sc.scenario, p.business_date, p.store_id, s.store_name,
       coalesce(r.delivered_orders,0) AS delivered_orders,
       r.latest_source_recorded_at,
       CASE WHEN r.store_id IS NULL THEN 'MISSING_SLICE' ELSE 'PRESENT' END AS coverage
FROM scenarios sc CROSS JOIN de_ops.expected_slice p
JOIN raw.stores s ON s.store_id = p.store_id
LEFT JOIN received r ON r.scenario = sc.scenario AND r.store_id = p.store_id
WHERE p.business_date = date '2025-11-04';

SELECT scenario, max(latest_source_recorded_at) AS latest_source_recorded_at,
       sum(delivered_orders)::bigint AS delivered_orders,
       count(*) FILTER (WHERE coverage = 'MISSING_SLICE') AS missing_slices,
       CASE WHEN bool_and(coverage = 'PRESENT') THEN 'READY' ELSE 'HOLD' END AS decision
FROM de_ops.delivery_baseline GROUP BY scenario ORDER BY scenario;

SELECT business_date, store_id, store_name
FROM de_ops.delivery_baseline
WHERE scenario = 'missing_slice' AND coverage = 'MISSING_SLICE'
ORDER BY business_date, store_id;
