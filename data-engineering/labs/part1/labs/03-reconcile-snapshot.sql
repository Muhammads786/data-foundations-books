-- Chapter 3: compare what arrived against the source contract.
CREATE TABLE IF NOT EXISTS de_landing.orders_snapshot (
    order_id bigint PRIMARY KEY, store_id text NOT NULL, charged_amount numeric(12,2)
);
CREATE TABLE IF NOT EXISTS de_landing.payments_snapshot (
    payment_id bigint, order_id bigint, amount numeric(12,2), payment_status text
);
CREATE TABLE IF NOT EXISTS de_ops.extract_manifest (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    business_date date NOT NULL, outcome text NOT NULL,
    source_orders bigint, target_orders bigint, payment_rows bigint,
    payment_keys bigint, missing_payment_keys bigint, orders_with_attempts bigint, payment_duplicate_keys bigint, payment_conflict_keys bigint,
    source_charged numeric, target_charged numeric
);
CREATE OR REPLACE PROCEDURE de_ops.pull_snapshot(
    for_day date DEFAULT date '2025-11-04', source_available boolean DEFAULT true
) LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE order_count bigint; landed_count bigint; source_total numeric; landed_total numeric;
BEGIN
    -- The flag simulates the read preflight so a failed pull isn't misreported as empty.
    IF NOT source_available THEN
        INSERT INTO de_ops.extract_manifest(business_date,outcome) VALUES (for_day,'SOURCE_FAILED');
        RETURN;
    END IF;

    SELECT count(*),sum(charged_amount) INTO order_count,source_total
    FROM clean.orders WHERE order_ts_local >= for_day::timestamp
      AND order_ts_local < (for_day + 1)::timestamp AND created_at < (for_day + 1)::timestamp;
    TRUNCATE de_landing.orders_snapshot, de_landing.payments_snapshot;
    INSERT INTO de_landing.orders_snapshot
    SELECT order_id,store_id,charged_amount::numeric(12,2)
    FROM clean.orders WHERE order_ts_local >= for_day::timestamp
      AND order_ts_local < (for_day + 1)::timestamp AND created_at < (for_day + 1)::timestamp;
    INSERT INTO de_landing.payments_snapshot
    SELECT p.payment_id,p.order_id,p.amount,p.payment_status
    FROM raw.payments p JOIN de_landing.orders_snapshot o USING(order_id);

    SELECT count(*),sum(charged_amount) INTO landed_count,landed_total FROM de_landing.orders_snapshot;
    IF (order_count,source_total) IS DISTINCT FROM (landed_count,landed_total)
       OR EXISTS (
        WITH source_keys AS (
            SELECT order_id FROM clean.orders WHERE order_ts_local >= for_day::timestamp
            AND order_ts_local < (for_day + 1)::timestamp AND created_at < (for_day + 1)::timestamp
        )
        (SELECT order_id FROM source_keys EXCEPT SELECT order_id FROM de_landing.orders_snapshot)
        UNION ALL
        (SELECT order_id FROM de_landing.orders_snapshot EXCEPT SELECT order_id FROM source_keys)
       ) THEN
        RAISE EXCEPTION 'Snapshot count or control total differs; do not publish';
    END IF;
    INSERT INTO de_ops.extract_manifest
        (business_date,outcome,source_orders,target_orders,payment_rows,payment_keys,missing_payment_keys,
         orders_with_attempts,payment_duplicate_keys,payment_conflict_keys,source_charged,target_charged)
    SELECT for_day,CASE WHEN order_count=0 THEN 'SOURCE_EMPTY' ELSE 'RECONCILED' END,
           order_count,landed_count,count(*),count(DISTINCT payment_id),count(*) FILTER (WHERE payment_id IS NULL),
           count(DISTINCT order_id),
           (SELECT count(*) FROM (
                SELECT payment_id FROM de_landing.payments_snapshot WHERE payment_id IS NOT NULL
                GROUP BY payment_id HAVING count(*)>1) d),
           (SELECT count(*) FROM (
                SELECT payment_id FROM de_landing.payments_snapshot WHERE payment_id IS NOT NULL
                GROUP BY payment_id HAVING count(DISTINCT (order_id,amount,payment_status))>1) d),
           source_total,landed_total
    FROM de_landing.payments_snapshot;
END $$;
CREATE OR REPLACE VIEW de_ops.payments_by_order AS
SELECT o.order_id, count(p.order_id) AS attempt_rows,
       count(DISTINCT p.payment_id) AS distinct_attempt_keys,
       count(p.order_id) FILTER (WHERE p.payment_status='captured') AS captured_rows
FROM de_landing.orders_snapshot o LEFT JOIN de_landing.payments_snapshot p USING(order_id)
GROUP BY o.order_id;
