-- Terminal-author comparison; run on a fresh packet state. Spark repeats these checks.
INSERT INTO de_landing.order_increment SELECT * FROM de_ops.ch06_expected(timestamp '2025-11-05 08:00',7) WHERE receipt_id<>'r4';
CALL de_ops.ch06_publish(timestamp '2025-11-05 08:00',7);
DO $$ BEGIN
    ASSERT (SELECT release_through FROM de_ops.source_cursor WHERE source_name='orders_training')=3;
    ASSERT (SELECT decision FROM de_ops.ch06_publish_attempt ORDER BY attempt_no DESC LIMIT 1)='HELD';
    ASSERT (SELECT count(*) FROM de_serving.ch06_published_receipts)=3;
END $$;
TRUNCATE de_landing.order_increment;
INSERT INTO de_landing.order_increment SELECT * FROM de_ops.ch06_expected(timestamp '2025-11-05 08:00',7);
CALL de_ops.ch06_publish(timestamp '2025-11-05 08:00',7);
DO $$ BEGIN
    ASSERT (SELECT release_through FROM de_ops.source_cursor WHERE source_name='orders_training')=7;
    ASSERT (SELECT count(*) FROM de_serving.ch06_published_receipts)=6;
    ASSERT (SELECT array_agg(receipt_id ORDER BY receipt_id) FROM de_ops.ch06_outside_window)=ARRAY['r6'];
END $$;
CALL de_ops.ch07_apply();
CALL de_ops.ch07_apply();
DO $$ BEGIN
    ASSERT (SELECT array_agg(order_id ORDER BY order_id) FROM de_staging.ch07_current_orders)=ARRAY[501::bigint,503];
    ASSERT (SELECT sum(amount) FROM de_staging.ch07_current_orders)=41.50;
    ASSERT (SELECT last_seq FROM de_ops.ch07_cursor)=3;
    ASSERT (SELECT count(*) FROM de_ops.ch07_applied)=3;
END $$;
BEGIN;
INSERT INTO de_ops.ch07_events VALUES (5,4,'ev-4','I',504,NULL,40.00),(6,6,'ev-6','I',506,NULL,60.00);
CALL de_ops.ch07_apply();
DO $$ BEGIN
    ASSERT NOT EXISTS(SELECT 1 FROM de_staging.ch07_current_orders WHERE order_id=504);
    ASSERT (SELECT last_seq FROM de_ops.ch07_cursor)=3;
    ASSERT (SELECT reason FROM de_quarantine.ch07_rejections ORDER BY rejection_id DESC LIMIT 1)='SEQUENCE_GAP';
END $$;
ROLLBACK;
BEGIN;
INSERT INTO de_ops.ch07_events VALUES (5,2,'ev-2','U',501,10.00,12.50);
CALL de_ops.ch07_apply();
DO $$ BEGIN
    ASSERT (SELECT amount FROM de_staging.ch07_current_orders WHERE order_id=501)=11.50;
    ASSERT (SELECT reason FROM de_quarantine.ch07_rejections ORDER BY rejection_id DESC LIMIT 1)='CONFLICTING_EVENT';
END $$;
ROLLBACK;
SELECT * FROM de_ops.source_cursor;
SELECT * FROM de_ops.ch06_outside_window;
SELECT * FROM de_staging.ch07_current_orders ORDER BY order_id;
SELECT operation,count(*) FROM raw.customer_changes GROUP BY operation ORDER BY operation;
