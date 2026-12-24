-- Run as df3_lab, the publisher, after Chapter 14 and ch15-setup.sql.
BEGIN;
CREATE TABLE IF NOT EXISTS bi_semantic.store_month_certified (
    store_id text NOT NULL,
    month_start date NOT NULL,
    orders bigint NOT NULL CHECK (orders > 0),
    goods_cents bigint NOT NULL,
    contract_version text NOT NULL,
    PRIMARY KEY (store_id, month_start)
);
-- Replace the complete snapshot atomically, not one store at a time.
TRUNCATE bi_semantic.store_month_certified;
INSERT INTO bi_semantic.store_month_certified
SELECT store_id, month_start, count(*),
       (round(sum(completed_goods), 2) * 100)::bigint,
       'completed-goods-store-v1'
FROM bi_semantic.v_orders_kpi
WHERE channel = 'store'
GROUP BY store_id, month_start;
ALTER TABLE bi_semantic.store_month_certified ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS s002_read ON bi_semantic.store_month_certified;
CREATE POLICY s002_read ON bi_semantic.store_month_certified
    FOR SELECT TO df3_store_s002 USING (store_id = 'S002');
REVOKE ALL ON bi_semantic.store_month_certified FROM PUBLIC;
GRANT SELECT ON bi_semantic.store_month_certified
    TO df3_store_s002, df3_store_unassigned;
COMMIT;
