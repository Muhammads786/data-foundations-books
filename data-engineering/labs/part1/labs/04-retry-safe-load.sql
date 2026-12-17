-- Chapter 4: batch identity is separate from the number of attempts.
CREATE TABLE IF NOT EXISTS de_staging.orders_current (
    order_id bigint PRIMARY KEY, store_id text NOT NULL, charged_amount numeric(12,2)
);
CREATE TABLE IF NOT EXISTS de_ops.batch_commits (
    batch_id text PRIMARY KEY, payload_digest text NOT NULL, rows_committed bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS de_ops.batch_runs (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id text NOT NULL, decision text NOT NULL CHECK(decision IN('COMMITTED','ALREADY_COMMITTED'))
);
CREATE OR REPLACE PROCEDURE de_ops.commit_snapshot(logical_batch text, fail_before_commit boolean DEFAULT false)
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE payload text; previous text; n bigint;
BEGIN
    -- Keep the example single-writer and prevent a snapshot changing mid-delivery.
    LOCK TABLE de_landing.orders_snapshot IN SHARE MODE;
    LOCK TABLE de_ops.batch_commits IN SHARE ROW EXCLUSIVE MODE;
    SELECT count(*),encode(sha256(convert_to(
           coalesce(jsonb_agg(to_jsonb(s) ORDER BY s.order_id),'[]'::jsonb)::text,'UTF8')),'hex')
      INTO n,payload FROM de_landing.orders_snapshot s;
    IF n=0 THEN RAISE EXCEPTION 'No accepted snapshot to publish'; END IF;
    SELECT payload_digest INTO previous FROM de_ops.batch_commits WHERE batch_id=logical_batch;
    IF FOUND THEN
        IF previous IS DISTINCT FROM payload THEN
            RAISE EXCEPTION 'Batch ID already belongs to different content';
        END IF;
        INSERT INTO de_ops.batch_runs(batch_id,decision) VALUES (logical_batch,'ALREADY_COMMITTED');
        RETURN;
    END IF;

    -- Current is the latest accepted bounded delivery, not the entire orders history.
    DELETE FROM de_staging.orders_current;
    INSERT INTO de_staging.orders_current SELECT * FROM de_landing.orders_snapshot;
    INSERT INTO de_ops.batch_commits VALUES (logical_batch,payload,n);
    INSERT INTO de_ops.batch_runs(batch_id,decision) VALUES (logical_batch,'COMMITTED');
    IF fail_before_commit THEN
        RAISE EXCEPTION USING ERRCODE='P0L04', MESSAGE='Training stop: before commit';
    END IF;
END $$;

-- Spark owns only this scratch table. PostgreSQL still controls the final commit.
CREATE TABLE IF NOT EXISTS de_staging.spark_retry_input (
    order_id bigint PRIMARY KEY, store_id text NOT NULL, charged_amount numeric(12,2)
);
CREATE OR REPLACE PROCEDURE de_ops.commit_spark_snapshot(logical_batch text)
LANGUAGE plpgsql SECURITY INVOKER AS $$
BEGIN
    LOCK TABLE de_staging.spark_retry_input, de_landing.orders_snapshot IN SHARE MODE;
    IF EXISTS (
        (SELECT * FROM de_staging.spark_retry_input EXCEPT SELECT * FROM de_landing.orders_snapshot)
        UNION ALL
        (SELECT * FROM de_landing.orders_snapshot EXCEPT SELECT * FROM de_staging.spark_retry_input)
    ) THEN RAISE EXCEPTION 'Spark candidate differs from the accepted snapshot'; END IF;
    CALL de_ops.commit_snapshot(logical_batch);
END $$;

-- Isolated examples for the money type check; never part of the published rows.
CREATE TABLE IF NOT EXISTS de_staging.spark_money_probe (
    case_id integer PRIMARY KEY, amount numeric(12,2)
);
