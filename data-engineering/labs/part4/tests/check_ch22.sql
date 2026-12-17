CALL de_ops.ch22_deliver('orders-2025-11-04-capstone',false,false);
CALL de_ops.ch22_deliver('orders-2025-11-04-capstone',true,true);
DO $$ BEGIN
    ASSERT (SELECT count(*) FROM de_serving.ch22_feed)=0;
    ASSERT (SELECT count(*) FROM de_dw.ch22_release)=0;
END $$;
-- A producer resends a valid envelope. Its original order key is unchanged.
INSERT INTO de_landing.ch22_receipts
SELECT 'resend-'||order_id,order_id,'ON_TIME' FROM de_landing.ch22_receipts
WHERE arrival='ON_TIME' AND order_id IS NOT NULL ORDER BY order_id LIMIT 1;
CALL de_ops.ch22_deliver('orders-2025-11-04-capstone',true,false);
CALL de_ops.ch22_deliver('orders-2025-11-04-capstone',true,false);
DO $$ BEGIN
    ASSERT (SELECT array_agg(outcome ORDER BY attempt_id) FROM de_ops.ch22_attempts)=
        ARRAY['HELD_RECONCILIATION','HELD_ROLLBACK','PUBLISHED','NO_OP'];
    ASSERT (SELECT count(*) FROM de_quarantine.ch22_held)=1;
    ASSERT (SELECT count(*) FROM de_ops.ch22_releases)=1;
    ASSERT (SELECT sum(line_count) FROM de_serving.ch22_feed)=100;
    ASSERT (SELECT sum(line_net) FROM de_serving.ch22_feed)=2091.65;
END $$;
SELECT outcome,expected_orders,staged_orders,rejected_receipts FROM de_ops.ch22_attempts ORDER BY attempt_id;
SELECT count(*) AS orders,sum(line_count) AS lines,sum(line_net) AS line_net,sum(captured) AS captured FROM de_serving.ch22_feed;
