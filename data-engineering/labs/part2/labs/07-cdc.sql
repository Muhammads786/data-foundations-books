-- Chapter 7. DF2-only order-change fixture; raw.customer_changes is update-only.
CREATE TABLE IF NOT EXISTS de_staging.ch07_prior_orders (order_id bigint PRIMARY KEY, amount numeric(12,2) NOT NULL);
INSERT INTO de_staging.ch07_prior_orders VALUES (501,10.00),(502,20.00) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS de_staging.ch07_current_orders (LIKE de_staging.ch07_prior_orders INCLUDING ALL);
CREATE TABLE IF NOT EXISTS de_ops.ch07_events (
    receipt_no integer PRIMARY KEY, source_seq integer NOT NULL, event_id text NOT NULL,
    op text NOT NULL CHECK(op IN('I','U','D')), order_id bigint NOT NULL,
    old_amount numeric(12,2), new_amount numeric(12,2)
);
-- Input order is deliberately different from authoritative source sequence.
-- These literals mirror fixtures/DF2-CH07-order-events-v1.0.csv for notebook use.
INSERT INTO de_ops.ch07_events VALUES
    (1,3,'ev-3','D',502,20.00,NULL),
    (2,1,'ev-1','I',503,NULL,30.00),
    (3,2,'ev-2','U',501,10.00,11.50),
    (4,2,'ev-2','U',501,10.00,11.50)
ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS de_ops.ch07_applied (
    source_seq integer PRIMARY KEY, event_id text UNIQUE NOT NULL, op text NOT NULL,
    order_id bigint NOT NULL, old_amount numeric(12,2), new_amount numeric(12,2)
);
CREATE TABLE IF NOT EXISTS de_ops.ch07_cursor (id boolean PRIMARY KEY CHECK(id), last_seq integer NOT NULL);
WITH initial AS (
    INSERT INTO de_ops.ch07_cursor VALUES(true,0) ON CONFLICT DO NOTHING RETURNING id
) INSERT INTO de_staging.ch07_current_orders SELECT p.* FROM de_staging.ch07_prior_orders p CROSS JOIN initial;
CREATE TABLE IF NOT EXISTS de_quarantine.ch07_rejections (
    rejection_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, reason text NOT NULL
);

CREATE OR REPLACE PROCEDURE de_ops.ch07_apply()
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE r record; highest integer; actual numeric; already de_ops.ch07_applied%ROWTYPE; rejection text;
BEGIN
    -- The lock is outside the exception block; there is one authoritative cursor.
    SELECT last_seq INTO STRICT highest FROM de_ops.ch07_cursor WHERE id FOR UPDATE;
    LOCK TABLE de_ops.ch07_events IN SHARE MODE;
    BEGIN
        FOR r IN SELECT * FROM de_ops.ch07_events ORDER BY source_seq,receipt_no LOOP
            SELECT * INTO already FROM de_ops.ch07_applied a
            WHERE a.event_id=r.event_id OR a.source_seq=r.source_seq LIMIT 1;
            IF FOUND THEN
                IF (already.source_seq,already.event_id,already.op,already.order_id,already.old_amount,already.new_amount)
                    IS DISTINCT FROM (r.source_seq,r.event_id,r.op,r.order_id,r.old_amount,r.new_amount) THEN
                    RAISE EXCEPTION USING ERRCODE='P0C07', MESSAGE='CONFLICTING_EVENT';
                END IF;
                CONTINUE;
            END IF;
            IF r.source_seq<>highest+1 THEN
                RAISE EXCEPTION USING ERRCODE='P0C07', MESSAGE='SEQUENCE_GAP';
            END IF;
            SELECT amount INTO actual FROM de_staging.ch07_current_orders WHERE order_id=r.order_id;
            IF r.op='I' AND NOT FOUND AND r.old_amount IS NULL AND r.new_amount IS NOT NULL THEN
                INSERT INTO de_staging.ch07_current_orders VALUES(r.order_id,r.new_amount);
            ELSIF r.op='U' AND FOUND AND actual=r.old_amount AND r.new_amount IS NOT NULL THEN
                UPDATE de_staging.ch07_current_orders SET amount=r.new_amount WHERE order_id=r.order_id;
            ELSIF r.op='D' AND FOUND AND actual=r.old_amount AND r.new_amount IS NULL THEN
                DELETE FROM de_staging.ch07_current_orders WHERE order_id=r.order_id;
            ELSE
                RAISE EXCEPTION USING ERRCODE='P0C07', MESSAGE='STATE_MISMATCH';
            END IF;
            INSERT INTO de_ops.ch07_applied VALUES(r.source_seq,r.event_id,r.op,r.order_id,r.old_amount,r.new_amount);
            highest:=r.source_seq;
        END LOOP;
        UPDATE de_ops.ch07_cursor SET last_seq=highest WHERE id;
    EXCEPTION WHEN SQLSTATE 'P0C07' THEN
        GET STACKED DIAGNOSTICS rejection=MESSAGE_TEXT;
        INSERT INTO de_quarantine.ch07_rejections(reason) VALUES(rejection);
    END;
END $$;

-- Read-only contrast: a shipped update chain is not a full I/U/D stream.
CREATE OR REPLACE VIEW de_ops.ch07_customer_chain AS
WITH ordered AS (
    SELECT customer_id,column_name,change_id,changed_at,operation,old_value,new_value,
           row_number() OVER chain AS position,lag(new_value) OVER chain AS previous_new
    FROM raw.customer_changes
    WINDOW chain AS (PARTITION BY customer_id,column_name ORDER BY changed_at,change_id)
)
SELECT *,CASE WHEN position=1 THEN 'FIRST_OBSERVED'
              WHEN previous_new IS NOT DISTINCT FROM old_value THEN 'CONTIGUOUS'
              ELSE 'REVIEW_CHAIN' END AS check_result
FROM ordered;
