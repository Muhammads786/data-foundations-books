TRUNCATE de_staging.order_backfill;
INSERT INTO de_staging.order_backfill SELECT * FROM de_ops.ch11_expected_lines
WHERE business_date>=DATE '2025-11-04' AND business_date<DATE '2025-11-07'
AND business_date<>DATE '2025-11-05';
CALL de_ops.ch11_publish('2025-11-04','2025-11-07');
DO $$ BEGIN
 ASSERT (SELECT decision FROM de_ops.backfill_manifest ORDER BY attempt_id DESC LIMIT 1)='HELD';
 ASSERT EXISTS(SELECT 1 FROM de_serving.ch11_order_lines WHERE order_id=-1);
END $$;
TRUNCATE de_staging.order_backfill;
INSERT INTO de_staging.order_backfill SELECT * FROM de_ops.ch11_expected_lines
WHERE business_date>=DATE '2025-11-04' AND business_date<DATE '2025-11-07';
CALL de_ops.ch11_publish('2025-11-04','2025-11-07');
CALL de_ops.ch11_publish('2025-11-04','2025-11-07');
DO $$ BEGIN
 ASSERT NOT EXISTS(SELECT 1 FROM de_serving.ch11_order_lines WHERE order_id=-1);
 ASSERT (SELECT removed_keys FROM de_ops.backfill_manifest ORDER BY attempt_id DESC OFFSET 1 LIMIT 1)=1;
 ASSERT (SELECT removed_keys FROM de_ops.backfill_manifest ORDER BY attempt_id DESC LIMIT 1)=0;
 ASSERT NOT EXISTS(SELECT 1 FROM de_ops.backfill_manifest WHERE outside_before<>outside_after);
 ASSERT NOT EXISTS((SELECT * FROM de_serving.ch11_order_lines EXCEPT SELECT * FROM de_ops.ch11_expected_lines)
                   UNION ALL (SELECT * FROM de_ops.ch11_expected_lines EXCEPT SELECT * FROM de_serving.ch11_order_lines));
END $$;
CALL de_ops.ch12_publish('orders-2025-11-04-v1');
CALL de_ops.ch12_publish('orders-2025-11-04-v1');
DO $$ BEGIN
 ASSERT (SELECT count(*) FROM de_ops.ch12_delivery_versions WHERE delivery_version='orders-2025-11-04-v1')=1;
 ASSERT (SELECT count(*) FROM de_serving.order_delivery WHERE delivery_version='orders-2025-11-04-v1')
        =(SELECT count(*) FROM de_ops.ch12_dw_reference);
 ASSERT (SELECT sum(net_line_amount) FROM de_serving.order_delivery WHERE delivery_version='orders-2025-11-04-v1')
        =(SELECT sum(net_line_amount) FROM de_ops.ch12_dw_reference);
 ASSERT (SELECT count(*) FROM de_ops.ch12_amount_contract)=2;
 ASSERT (SELECT source_total_amount=goods_amount FROM de_ops.ch12_amount_contract WHERE era='BEFORE');
 ASSERT (SELECT source_total_amount=charged_amount FROM de_ops.ch12_amount_contract WHERE era='AFTER');
END $$;
SELECT decision,staged_rows,removed_keys,outside_before=outside_after AS unchanged FROM de_ops.backfill_manifest ORDER BY attempt_id;
SELECT delivery_version,row_count,line_net,payload_sha256 FROM de_ops.ch12_delivery_versions ORDER BY delivery_version;
SELECT * FROM de_ops.ch12_amount_contract ORDER BY business_date;
