CREATE VIEW de_ops.ch22_headers AS
SELECT order_id,order_ts_local::date AS business_date,store_id
FROM clean.orders WHERE order_ts_local::date=DATE '2025-11-04' AND NOT dq_future_ts;

CREATE TABLE de_landing.ch22_receipts(
    receipt_id text PRIMARY KEY, order_id bigint, arrival text NOT NULL
);
INSERT INTO de_landing.ch22_receipts
SELECT 'order-'||order_id, order_id,
       CASE WHEN order_id=min(order_id) OVER () THEN 'LATE' ELSE 'ON_TIME' END
FROM de_ops.ch22_headers;
INSERT INTO de_landing.ch22_receipts VALUES ('broken-envelope',NULL,'ON_TIME');

CREATE TABLE de_quarantine.ch22_held (
    receipt_id text PRIMARY KEY, reason text NOT NULL
);
CREATE TABLE de_staging.ch22_keys(order_id bigint PRIMARY KEY);
CREATE VIEW de_ops.ch22_gold AS
WITH line AS (
    SELECT order_id,count(*) AS line_count,sum(net_line_amount)::numeric(16,2) AS line_net
    FROM dw.fact_sales WHERE date_key=20251104 GROUP BY order_id
), paid AS (
    SELECT order_id,sum(amount)::numeric(16,2) AS captured
    FROM raw.payments WHERE payment_status='captured' GROUP BY order_id
)
SELECT h.business_date,h.order_id,coalesce(r.region_id,'UNKNOWN') AS region,
       l.line_count,l.line_net,coalesce(p.captured,0.00)::numeric(16,2) AS captured
FROM de_ops.ch22_headers h JOIN line l USING(order_id)
LEFT JOIN raw.stores s USING(store_id) LEFT JOIN raw.regions r USING(region_id)
LEFT JOIN paid p USING(order_id);

CREATE VIEW de_ops.ch22_candidate AS
WITH line AS (
    SELECT order_id,count(*) AS line_count,sum(i.line_total)::numeric(16,2) AS line_net
    FROM raw.order_items i JOIN de_staging.ch22_keys USING(order_id) GROUP BY order_id
), paid AS (
    SELECT order_id,sum(amount)::numeric(16,2) AS captured
    FROM raw.payments JOIN de_staging.ch22_keys USING(order_id)
    WHERE payment_status='captured' GROUP BY order_id
)
SELECT h.business_date,h.order_id,coalesce(r.region_id,'UNKNOWN') AS region,
       l.line_count,l.line_net,coalesce(p.captured,0.00)::numeric(16,2) AS captured
FROM de_ops.ch22_headers h JOIN line l USING(order_id)
LEFT JOIN raw.stores s USING(store_id) LEFT JOIN raw.regions r USING(region_id)
LEFT JOIN paid p USING(order_id);

CREATE TABLE de_dw.ch22_release (
    release_id text NOT NULL, business_date date NOT NULL,order_id bigint NOT NULL,
    region text NOT NULL,line_count bigint NOT NULL,line_net numeric(16,2) NOT NULL,
    captured numeric(16,2) NOT NULL,PRIMARY KEY (release_id,order_id)
);
CREATE TABLE de_ops.ch22_releases (
    release_id text PRIMARY KEY, payload_sha text NOT NULL
);
CREATE TABLE de_ops.ch22_attempts (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id text NOT NULL, outcome text NOT NULL, expected_orders bigint NOT NULL,
    staged_orders bigint NOT NULL, rejected_receipts bigint NOT NULL
);
CREATE VIEW de_serving.ch22_feed AS
SELECT v.* FROM de_dw.ch22_release v JOIN de_ops.ch22_releases r USING(release_id);

CREATE PROCEDURE de_ops.ch22_deliver(label text, include_late boolean, force_failure boolean)
LANGUAGE plpgsql AS $$
DECLARE pay_hash text; prev_hash text; total bigint; staged bigint; decision text;
BEGIN
    LOCK TABLE de_ops.ch22_releases IN SHARE ROW EXCLUSIVE MODE;
    LOCK TABLE de_landing.ch22_receipts IN SHARE MODE;
    INSERT INTO de_quarantine.ch22_held
    SELECT receipt_id,'MISSING_ORDER_ID' FROM de_landing.ch22_receipts
    WHERE order_id IS NULL AND (include_late OR arrival='ON_TIME') ON CONFLICT DO NOTHING;
    TRUNCATE de_staging.ch22_keys;
    INSERT INTO de_staging.ch22_keys
    SELECT DISTINCT order_id FROM de_landing.ch22_receipts
    WHERE order_id IS NOT NULL AND (include_late OR arrival='ON_TIME');
    SELECT count(*) INTO total FROM de_ops.ch22_gold;
    SELECT count(*) INTO staged FROM de_staging.ch22_keys;
    IF staged<>total OR EXISTS (
       (SELECT * FROM de_ops.ch22_candidate EXCEPT ALL SELECT * FROM de_ops.ch22_gold)
       UNION ALL
       (SELECT * FROM de_ops.ch22_gold EXCEPT ALL SELECT * FROM de_ops.ch22_candidate)
    ) THEN
        decision:='HELD_RECONCILIATION';
    ELSE
        SELECT encode(sha256(convert_to(jsonb_agg(to_jsonb(c) ORDER BY order_id)::text,'UTF8')),'hex')
        INTO pay_hash FROM de_ops.ch22_candidate c;
        SELECT payload_sha INTO prev_hash FROM de_ops.ch22_releases WHERE release_id=label;
        IF FOUND THEN
            IF prev_hash<>pay_hash THEN RAISE EXCEPTION 'Release id reused for different content'; END IF;
            decision:='NO_OP';
        ELSE
            BEGIN
                INSERT INTO de_dw.ch22_release SELECT label,c.* FROM de_ops.ch22_candidate c;
                IF force_failure THEN
                    RAISE SQLSTATE 'P0022' USING MESSAGE='Deliberate capstone publish failure';
                END IF;
                INSERT INTO de_ops.ch22_releases VALUES(label,pay_hash);
                decision:='PUBLISHED';
            EXCEPTION WHEN SQLSTATE 'P0022' THEN
                decision:='HELD_ROLLBACK';
            END;
        END IF;
    END IF;
    INSERT INTO de_ops.ch22_attempts(release_id,outcome,expected_orders,staged_orders,rejected_receipts)
    SELECT label,decision,total,staged,count(*) FROM de_quarantine.ch22_held;
END;
$$;
