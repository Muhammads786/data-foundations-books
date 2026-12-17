-- Chapter 9: keep source wall time, business day and comparable UTC separate.
CREATE OR REPLACE FUNCTION de_ops.ch09_utc_choices(wall timestamp, zone text)
RETURNS TABLE(utc_guess timestamp) LANGUAGE sql STABLE AS $$
  WITH possible AS (
      SELECT DISTINCT ((probe AT TIME ZONE 'UTC') AT TIME ZONE zone)-probe AS source_offset
      FROM generate_series(wall-interval '2 days',wall+interval '2 days',interval '1 day') p(probe)
  )
  SELECT wall-source_offset FROM possible
  WHERE (((wall-source_offset) AT TIME ZONE 'UTC') AT TIME ZONE zone) = wall
$$;
-- The comparison is intentionally bounded to the SCT AU zones and the selected date range.
CREATE OR REPLACE VIEW de_ops.ch09_clock_inputs AS
WITH orders AS (
    SELECT DISTINCT ON(o.order_id) o.order_id,o.store_id,o.order_ts
    FROM raw.orders o WHERE o.order_id IN(1,56,84)
    ORDER BY o.order_id,o.created_at NULLS LAST,o.order_ts,o.store_id
),
store_zone AS (
    SELECT o.*, CASE WHEN o.store_id='S000' THEN 'UTC' ELSE r.timezone END AS source_zone
    FROM orders o JOIN raw.stores s USING(store_id) JOIN raw.regions r USING(region_id)
)
SELECT 'order-'||order_id AS record_id,'order'::text AS source_kind,
       order_id,store_id,order_ts AS source_wall,source_zone,
       CASE WHEN store_id='S000' THEN 'Australia/Sydney' ELSE source_zone END AS business_zone
FROM store_zone
UNION ALL
SELECT 'payment-'||p.payment_id,'payment',p.order_id,o.store_id,p.payment_ts,o.source_zone,
       CASE WHEN o.store_id='S000' THEN 'Australia/Sydney' ELSE o.source_zone END
FROM raw.payments p JOIN store_zone o USING(order_id)
UNION ALL
SELECT id,'fixture',NULL,NULL,source_wall,'Australia/Sydney','Australia/Sydney'
FROM (VALUES ('edge-gap',timestamp '2025-10-05 02:30'),('edge-fold',timestamp '2025-04-06 02:30'),
             ('edge-normal',timestamp '2025-10-05 03:30')) f(id,source_wall);

CREATE OR REPLACE VIEW de_staging.order_clock AS
SELECT i.*, c.choice_count,
       CASE WHEN c.choice_count=1 THEN c.earliest_utc END AS utc_wall,
       CASE WHEN c.choice_count=1 THEN ((c.earliest_utc AT TIME ZONE 'UTC') AT TIME ZONE i.business_zone)::date END AS business_date,
       CASE c.choice_count WHEN 0 THEN 'NONEXISTENT_WALL_TIME' WHEN 1 THEN 'OK' ELSE 'AMBIGUOUS_WALL_TIME' END AS decision
FROM de_ops.ch09_clock_inputs i
CROSS JOIN LATERAL (SELECT count(*) AS choice_count,min(utc_guess) AS earliest_utc
                    FROM de_ops.ch09_utc_choices(i.source_wall,i.source_zone)) c;

CREATE OR REPLACE VIEW de_quarantine.order_clock_exceptions AS
SELECT record_id,source_wall,source_zone,decision FROM de_staging.order_clock WHERE decision<>'OK';
