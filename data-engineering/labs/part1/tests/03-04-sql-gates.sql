CALL de_ops.pull_snapshot(date '2025-11-04',false);
CALL de_ops.pull_snapshot(date '1900-01-01');
CALL de_ops.pull_snapshot();
DO $$
BEGIN
    ASSERT (SELECT array_agg(outcome ORDER BY run_id) FROM
       (SELECT * FROM de_ops.extract_manifest ORDER BY run_id DESC LIMIT 3) t)
       = ARRAY['SOURCE_FAILED','SOURCE_EMPTY','RECONCILED'];
    ASSERT (SELECT source_orders=32 AND target_orders=32 AND source_charged=target_charged
            FROM de_ops.extract_manifest ORDER BY run_id DESC LIMIT 1);
    ASSERT (SELECT count(*) FROM de_ops.payments_by_order)=32;
END $$;
CALL de_ops.commit_snapshot('sct-orders-2025-11-04-r1');
-- This second invocation models a successful commit whose acknowledgement got lost.
CALL de_ops.commit_snapshot('sct-orders-2025-11-04-r1');
DO $$
DECLARE before_rows jsonb;
BEGIN
    SELECT jsonb_agg(to_jsonb(x) ORDER BY order_id) INTO before_rows FROM de_staging.orders_current x;
    BEGIN
        CALL de_ops.commit_snapshot('sct-orders-failed-dry-run',true);
        RAISE EXCEPTION 'Expected training stop did not happen';
    EXCEPTION WHEN SQLSTATE 'P0L04' THEN
        NULL;
    END;
    ASSERT before_rows=(SELECT jsonb_agg(to_jsonb(x) ORDER BY order_id) FROM de_staging.orders_current x);
    ASSERT NOT EXISTS(SELECT 1 FROM de_ops.batch_commits WHERE batch_id='sct-orders-failed-dry-run');
    ASSERT NOT EXISTS(SELECT 1 FROM de_ops.batch_runs WHERE batch_id='sct-orders-failed-dry-run');
    ASSERT (SELECT count(*) FROM de_ops.batch_commits WHERE batch_id='sct-orders-2025-11-04-r1')=1;
    ASSERT (SELECT decision FROM de_ops.batch_runs ORDER BY attempt_id DESC LIMIT 1)='ALREADY_COMMITTED';
END $$;
SELECT business_date,outcome,source_orders,target_orders,payment_rows,payment_keys,orders_with_attempts,
       source_charged,target_charged FROM de_ops.extract_manifest ORDER BY run_id DESC LIMIT 3;
SELECT batch_id,decision FROM de_ops.batch_runs ORDER BY attempt_id;
