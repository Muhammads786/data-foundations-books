-- Chapter 12. Use the previously accepted Packet 1 order snapshot, not raw summed headers.
CREATE TABLE IF NOT EXISTS de_dw.fact_order_line (
    delivery_version text NOT NULL,order_id bigint NOT NULL,line_number integer NOT NULL,
    date_key integer NOT NULL,store_key integer NOT NULL,product_key integer NOT NULL,
    quantity integer NOT NULL,transaction_unit_price numeric(10,2) NOT NULL,
    gross_amount numeric(14,2) NOT NULL,line_discount numeric(12,2) NOT NULL,
    net_line_amount numeric(12,2) NOT NULL,
    PRIMARY KEY(delivery_version,order_id,line_number)
);
CREATE TABLE IF NOT EXISTS de_ops.ch12_delivery_versions (
    delivery_version text PRIMARY KEY, row_count bigint NOT NULL,
    line_net numeric(16,2) NOT NULL,payload_sha256 text NOT NULL
);
CREATE OR REPLACE VIEW de_ops.ch12_candidate AS
SELECT o.order_id,i.line_number,to_char(o.order_ts_local,'YYYYMMDD')::integer AS date_key,
       ds.store_key,coalesce(dp.product_key,-1) AS product_key,i.quantity,
       i.unit_price::numeric(10,2) AS transaction_unit_price,
       (i.quantity*i.unit_price)::numeric(14,2) AS gross_amount,
       i.discount_amount::numeric(12,2) AS line_discount,i.line_total::numeric(12,2) AS net_line_amount
FROM de_staging.orders_current accepted JOIN clean.orders o USING(order_id)
JOIN raw.order_items i USING(order_id)
JOIN dw.dim_store ds ON ds.store_id=o.store_id
LEFT JOIN dw.dim_product dp ON dp.product_id=i.product_id
WHERE NOT o.dq_future_ts;

CREATE OR REPLACE VIEW de_ops.ch12_dw_reference AS
SELECT w.order_id,w.line_number,w.date_key,w.store_key,w.product_key,w.quantity,
       w.gross_amount::numeric(14,2) AS gross_amount,
       w.line_discount::numeric(12,2) AS line_discount,w.net_line_amount::numeric(12,2) AS net_line_amount
FROM dw.fact_sales w JOIN de_staging.orders_current a USING(order_id);

CREATE OR REPLACE PROCEDURE de_ops.ch12_publish(release_id text)
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE n bigint; total numeric; payload text; old_payload text;
BEGIN
    LOCK TABLE de_staging.orders_current IN SHARE MODE;
    LOCK TABLE de_ops.ch12_delivery_versions IN SHARE ROW EXCLUSIVE MODE;
    WITH mine AS (
        SELECT order_id,line_number,date_key,store_key,product_key,quantity,gross_amount,line_discount,net_line_amount
        FROM de_ops.ch12_candidate
    )
    SELECT count(*) INTO n FROM (
        (SELECT * FROM mine EXCEPT ALL SELECT * FROM de_ops.ch12_dw_reference)
        UNION ALL
        (SELECT * FROM de_ops.ch12_dw_reference EXCEPT ALL SELECT * FROM mine)
    ) differences;
    IF n<>0 THEN RAISE EXCEPTION 'Warehouse line reconciliation failed'; END IF;
    SELECT count(*),sum(net_line_amount),
           encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(c) ORDER BY order_id,line_number),'[]'::jsonb)::text,'UTF8')),'hex')
    INTO n,total,payload FROM de_ops.ch12_candidate c;
    IF n=0 THEN RAISE EXCEPTION 'Empty output requires a separate release decision'; END IF;
    SELECT payload_sha256 INTO old_payload FROM de_ops.ch12_delivery_versions WHERE delivery_version=release_id;
    IF FOUND THEN
        IF old_payload IS DISTINCT FROM payload THEN RAISE EXCEPTION 'Release ID has different content'; END IF;
        RETURN;
    END IF;
    INSERT INTO de_dw.fact_order_line SELECT release_id,c.* FROM de_ops.ch12_candidate c;
    INSERT INTO de_ops.ch12_delivery_versions VALUES(release_id,n,total,payload);
END $$;
CREATE OR REPLACE VIEW de_serving.order_delivery AS
SELECT f.*,r.row_count AS version_rows,r.line_net AS version_line_net,r.payload_sha256
FROM de_dw.fact_order_line f JOIN de_ops.ch12_delivery_versions r USING(delivery_version);

-- Trace the historical source-total definition on known pre/post-date exercises.
CREATE OR REPLACE VIEW de_ops.ch12_amount_contract AS
WITH candidates AS (
 SELECT order_id,order_ts_local::date AS business_date,goods_amount,delivery_fee,charged_amount,source_total_amount,
        CASE WHEN order_ts_local < timestamp '2025-07-01' THEN 'BEFORE' ELSE 'AFTER' END AS era,
        row_number() OVER (PARTITION BY order_ts_local<timestamp '2025-07-01' ORDER BY order_ts_local,order_id) AS rn
 FROM clean.orders
 WHERE order_ts_local>=timestamp '2025-06-28' AND order_ts_local<timestamp '2025-07-04'
 AND delivery_fee>0
 AND ((order_ts_local<timestamp '2025-07-01' AND source_total_amount=goods_amount)
   OR (order_ts_local>=timestamp '2025-07-01' AND source_total_amount=charged_amount))
)
SELECT era,order_id,business_date,goods_amount,delivery_fee,source_total_amount,charged_amount
FROM candidates WHERE rn=1;
