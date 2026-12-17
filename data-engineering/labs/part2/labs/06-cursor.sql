-- Chapter 6. UTC created_at remains a timestamp without time zone in this fixture.
-- lab_created_at/release_seq are deliberately simulated observation metadata.
CREATE OR REPLACE VIEW de_ops.ch06_sealed_source AS
WITH visibility(receipt_id,order_id,lab_created_at,release_seq) AS (
    VALUES ('r1',56,timestamp '2025-11-03 09:00',1),
           ('r2',84,timestamp '2025-11-04 09:00',2),
           ('r3',84,timestamp '2025-11-04 09:00',3),
           ('r4',1147,timestamp '2025-11-04 09:00',4),
           ('r5',1442,timestamp '2025-11-04 06:00',5),
           ('r6',1449,timestamp '2025-11-02 06:00',6),
           ('r7',1707,timestamp '2025-11-05 08:00',7)
), payload AS (
    SELECT DISTINCT ON (order_id) order_id,store_id,created_at,total_amount
    FROM raw.orders WHERE order_id IN (56,84,1147,1442,1449,1707)
    ORDER BY order_id,created_at NULLS LAST,store_id,total_amount
)
SELECT v.receipt_id,v.order_id,p.store_id,p.created_at AS raw_created_at,
       p.total_amount::numeric(12,2) AS raw_total_amount,
       v.lab_created_at,v.release_seq
FROM visibility v JOIN payload p ON p.order_id=v.order_id;

CREATE TABLE IF NOT EXISTS de_landing.order_increment (
    receipt_id text PRIMARY KEY, order_id bigint NOT NULL, store_id text NOT NULL,
    raw_created_at timestamp, raw_total_amount numeric(12,2),
    lab_created_at timestamp NOT NULL, release_seq integer NOT NULL
);
CREATE TABLE IF NOT EXISTS de_serving.ch06_published_receipts (LIKE de_landing.order_increment INCLUDING ALL);
CREATE TABLE IF NOT EXISTS de_ops.source_cursor (
    source_name text PRIMARY KEY,
    created_through timestamp NOT NULL, release_through integer NOT NULL
);
CREATE TABLE IF NOT EXISTS de_ops.ch06_publish_attempt (
    attempt_no bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_boundary integer NOT NULL, decision text NOT NULL CHECK(decision IN('HELD','PUBLISHED')),
    reason text NOT NULL
);
INSERT INTO de_ops.source_cursor VALUES ('orders_training',timestamp '2025-11-04 09:00',3) ON CONFLICT DO NOTHING;
INSERT INTO de_serving.ch06_published_receipts SELECT * FROM de_ops.ch06_sealed_source
WHERE release_seq<=3 ON CONFLICT DO NOTHING;

CREATE OR REPLACE FUNCTION de_ops.ch06_expected(upper_created timestamp, visibility_limit integer)
RETURNS SETOF de_landing.order_increment LANGUAGE sql STABLE AS $$
    SELECT s.* FROM de_ops.ch06_sealed_source s CROSS JOIN de_ops.source_cursor c
    WHERE c.source_name='orders_training' AND s.release_seq<=visibility_limit
      AND s.lab_created_at BETWEEN c.created_through-interval '1 day' AND upper_created
$$;
CREATE OR REPLACE PROCEDURE de_ops.ch06_publish(upper_created timestamp, visibility_limit integer)
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE checkpoint de_ops.source_cursor%ROWTYPE;
BEGIN
    SELECT * INTO STRICT checkpoint FROM de_ops.source_cursor WHERE source_name='orders_training' FOR UPDATE;
    IF upper_created<checkpoint.created_through OR visibility_limit<checkpoint.release_through THEN
        RAISE EXCEPTION 'Publication boundary cannot move backward';
    END IF;
    LOCK TABLE de_landing.order_increment IN SHARE MODE;
    IF EXISTS (
        (SELECT * FROM de_ops.ch06_expected(upper_created,visibility_limit) EXCEPT SELECT * FROM de_landing.order_increment)
        UNION ALL
        (SELECT * FROM de_landing.order_increment EXCEPT SELECT * FROM de_ops.ch06_expected(upper_created,visibility_limit))
    ) THEN
        INSERT INTO de_ops.ch06_publish_attempt(release_boundary,decision,reason)
        VALUES (visibility_limit,'HELD','CANDIDATE_MISMATCH');
        RETURN;
    END IF;
    INSERT INTO de_serving.ch06_published_receipts SELECT * FROM de_landing.order_increment
    ON CONFLICT(receipt_id) DO NOTHING;
    UPDATE de_ops.source_cursor SET created_through=upper_created,release_through=visibility_limit
    WHERE source_name='orders_training';
    INSERT INTO de_ops.ch06_publish_attempt(release_boundary,decision,reason)
    VALUES (visibility_limit,'PUBLISHED','BOUNDED_COHORT_MATCHED');
END $$;
CREATE OR REPLACE VIEW de_ops.ch06_outside_window AS
SELECT s.receipt_id,s.release_seq,'OUTSIDE_OVERLAP'::text AS reason
FROM de_ops.ch06_sealed_source s CROSS JOIN de_ops.source_cursor c
WHERE c.source_name='orders_training' AND s.release_seq<=c.release_through
  AND s.lab_created_at<c.created_through-interval '1 day'
  AND NOT EXISTS(SELECT 1 FROM de_serving.ch06_published_receipts p WHERE p.receipt_id=s.receipt_id);
