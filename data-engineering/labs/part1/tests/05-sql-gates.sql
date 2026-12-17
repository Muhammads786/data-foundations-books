DO $$
BEGIN
    ASSERT (SELECT array_agg(order_id ORDER BY order_id) FROM de_staging.orders_dedup)=ARRAY[56::bigint];
    ASSERT (SELECT copies FROM de_staging.orders_dedup WHERE order_id=56)=2;
    ASSERT (SELECT item_rows FROM de_staging.orders_dedup WHERE order_id=56)
      =(SELECT count(*) FROM raw.order_items WHERE order_id=56);
    ASSERT (SELECT reason FROM de_quarantine.order_conflicts WHERE order_id=84)='CONFLICTING_PAYLOAD';
    ASSERT (SELECT copies=3 AND payload_versions=2 FROM de_quarantine.order_conflicts WHERE order_id=84);
    ASSERT (SELECT count(*) FROM raw.orders WHERE order_id=84)=2;
END $$;
SELECT * FROM de_staging.orders_dedup ORDER BY order_id;
SELECT * FROM de_quarantine.order_conflicts ORDER BY order_id;
