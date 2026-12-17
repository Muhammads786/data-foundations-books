-- Chapter 2: Publish a bounded preview, reject a broken copy, then repair it.
-- Run Chapter 1's tiny source manifest first. This is a training preview.
CREATE TABLE IF NOT EXISTS de_landing.orders_preview_input (
    business_date date NOT NULL, order_id bigint NOT NULL,
    store_id text NOT NULL, charged_amount numeric(12,2)
);
CREATE TABLE IF NOT EXISTS de_staging.orders_preview_candidate (
    business_date date NOT NULL, order_id bigint PRIMARY KEY,
    store_id text NOT NULL, charged_amount numeric(12,2)
);
CREATE TABLE IF NOT EXISTS de_serving.orders_preview (
    business_date date NOT NULL, order_id bigint PRIMARY KEY,
    store_id text NOT NULL, charged_amount numeric(12,2)
);
CREATE TABLE IF NOT EXISTS de_ops.preview_attempts (
    attempt bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    scenario text NOT NULL, staged_orders bigint NOT NULL,
    missing_slices bigint NOT NULL, unexpected_slices bigint NOT NULL,
    decision text NOT NULL CHECK (decision IN ('PUBLISHED','HELD'))
);

CREATE OR REPLACE PROCEDURE de_ops.build_orders_preview(omitted_store text DEFAULT NULL)
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE n_rows bigint; n_missing bigint; n_unexpected bigint; n_expected bigint;
BEGIN
    TRUNCATE de_landing.orders_preview_input, de_staging.orders_preview_candidate;
    INSERT INTO de_landing.orders_preview_input
    SELECT date '2025-11-04', order_id, store_id, charged_amount::numeric(12,2)
    FROM clean.orders
    WHERE order_ts_local >= timestamp '2025-11-04 00:00'
      AND order_ts_local <  timestamp '2025-11-05 00:00'
      AND created_at < timestamp '2025-11-05 00:00'
      AND store_id IS DISTINCT FROM omitted_store;

    INSERT INTO de_staging.orders_preview_candidate
    SELECT * FROM de_landing.orders_preview_input;

    SELECT count(*) INTO n_rows FROM de_staging.orders_preview_candidate;
    SELECT count(*) INTO n_expected FROM de_ops.expected_slice WHERE business_date = date '2025-11-04';
    SELECT count(*) INTO n_missing FROM de_ops.expected_slice p
    WHERE p.business_date = date '2025-11-04' AND NOT EXISTS (
        SELECT 1 FROM de_staging.orders_preview_candidate c
        WHERE (c.business_date,c.store_id) = (p.business_date,p.store_id));
    SELECT count(DISTINCT store_id) INTO n_unexpected FROM de_staging.orders_preview_candidate c
    WHERE NOT EXISTS (SELECT 1 FROM de_ops.expected_slice p
        WHERE (c.business_date,c.store_id) = (p.business_date,p.store_id));

    IF n_expected > 0 AND n_rows > 0 AND n_missing = 0 AND n_unexpected = 0 THEN
        DELETE FROM de_serving.orders_preview WHERE business_date = date '2025-11-04';
        INSERT INTO de_serving.orders_preview SELECT * FROM de_staging.orders_preview_candidate;
        INSERT INTO de_ops.preview_attempts(scenario,staged_orders,missing_slices,unexpected_slices,decision)
        VALUES (coalesce(omitted_store,'complete'),n_rows,n_missing,n_unexpected,'PUBLISHED');
    ELSE
        INSERT INTO de_ops.preview_attempts(scenario,staged_orders,missing_slices,unexpected_slices,decision)
        VALUES (coalesce(omitted_store,'complete'),n_rows,n_missing,n_unexpected,'HELD');
    END IF;
END $$;
