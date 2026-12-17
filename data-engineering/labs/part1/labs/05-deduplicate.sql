-- Chapter 5: collapse equivalent retries, quarantine disagreements.
-- An isolated, deliberately conflicting copy of order 84 is added as a scenario;
-- no change is made to raw.orders or to raw.order_items.
CREATE OR REPLACE VIEW de_ops.dedup_inputs AS
WITH originals AS (
    SELECT o.order_id, o.order_number, o.created_at, o.updated_at,
           to_jsonb(o)-ARRAY['created_at','updated_at'] AS payload,
           'raw.orders'::text AS origin
    FROM raw.orders o WHERE o.order_id IN (56,84)
),
base_84 AS (
    SELECT * FROM originals WHERE order_id=84
    ORDER BY created_at NULLS LAST, updated_at NULLS LAST, payload::text LIMIT 1
)
SELECT * FROM originals
UNION ALL
SELECT order_id,order_number,created_at,updated_at,
       jsonb_set(payload,'{order_status}',to_jsonb('training_conflict'::text)),
       'fixture:ch05-order84-conflict'
FROM base_84;

CREATE OR REPLACE VIEW de_quarantine.order_conflicts AS
SELECT order_id, 'CONFLICTING_PAYLOAD'::text AS reason,
       count(*) AS copies, count(DISTINCT payload) AS payload_versions,
       array_agg(DISTINCT origin ORDER BY origin) AS origins
FROM de_ops.dedup_inputs
GROUP BY order_id HAVING count(DISTINCT payload)>1;

CREATE OR REPLACE VIEW de_staging.orders_dedup AS
WITH equivalent AS (
    SELECT order_id,count(*) AS copies
    FROM de_ops.dedup_inputs GROUP BY order_id HAVING count(DISTINCT payload)=1
),
ranked AS (
    SELECT i.*,e.copies,
           row_number() OVER(PARTITION BY i.order_id
                ORDER BY i.created_at NULLS LAST, i.updated_at NULLS LAST,i.origin,i.payload::text) AS rn
    FROM de_ops.dedup_inputs i JOIN equivalent e USING(order_id)
),
legitimate_items AS (
    SELECT order_id,count(*) AS item_rows,count(DISTINCT order_item_id) AS item_keys
    FROM raw.order_items WHERE order_id IN(56,84) GROUP BY order_id
)
SELECT r.order_id,r.order_number,r.created_at AS first_source_recorded_at,
       r.origin,r.copies, coalesce(li.item_rows,0) AS item_rows,
       coalesce(li.item_keys,0) AS item_keys
FROM ranked r LEFT JOIN legitimate_items li USING(order_id)
WHERE r.rn=1;
