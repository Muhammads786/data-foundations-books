-- The chapter gates have populated the accepted 4 Nov lab state.
DO $$
BEGIN
    ASSERT (SELECT count(*) FILTER (WHERE coverage='PRESENT')::numeric / count(*)*100
            FROM de_ops.delivery_baseline WHERE scenario='missing_slice')=87.5;
    ASSERT (SELECT count(*) FROM de_ops.delivery_baseline WHERE scenario='missing_slice' AND coverage='MISSING_SLICE')=1;
    ASSERT (SELECT source_orders=target_orders AND source_charged=target_charged AND payment_duplicate_keys=0
                    AND payment_conflict_keys=0 FROM de_ops.extract_manifest WHERE outcome='RECONCILED' ORDER BY run_id DESC LIMIT 1);
    ASSERT (SELECT sum(attempt_rows) FROM de_ops.payments_by_order)=35;
    ASSERT (SELECT count(DISTINCT order_id) FROM de_ops.payments_by_order)=32;
    ASSERT (SELECT count(*) FROM de_ops.payments_by_order WHERE attempt_rows>1)=3;
END $$;
BEGIN;
CALL de_ops.build_orders_preview('S000');
DO $$
BEGIN
    ASSERT (SELECT staged_orders=20 AND missing_slices=1 AND decision='HELD'
            FROM de_ops.preview_attempts ORDER BY attempt DESC LIMIT 1);
    ASSERT (SELECT count(*) FROM de_serving.orders_preview)=32;
END $$;
ROLLBACK;

BEGIN;
DO $$
DECLARE seen text;
BEGIN
    BEGIN
        UPDATE de_landing.orders_snapshot SET charged_amount=charged_amount+0.01
        WHERE order_id=(SELECT min(order_id) FROM de_landing.orders_snapshot);
        CALL de_ops.commit_snapshot('sct-orders-2025-11-04-r1');
        RAISE EXCEPTION USING ERRCODE='P0A04', MESSAGE='Expected mismatch did not occur';
    EXCEPTION WHEN raise_exception THEN
        GET STACKED DIAGNOSTICS seen = MESSAGE_TEXT;
        ASSERT seen='Batch ID already belongs to different content';
    END;
    ASSERT (SELECT count(*) FROM de_ops.batch_commits WHERE batch_id='sct-orders-2025-11-04-r1')=1;
    ASSERT (SELECT sum(charged_amount) FROM de_landing.orders_snapshot)=2181.15;
END $$;
ROLLBACK;

SELECT order_id,attempt_rows FROM de_ops.payments_by_order WHERE attempt_rows>1 ORDER BY order_id;
SELECT order_id,origin,payload->>'order_status' AS order_status FROM de_ops.dedup_inputs
WHERE order_id=84 ORDER BY order_status,origin;
