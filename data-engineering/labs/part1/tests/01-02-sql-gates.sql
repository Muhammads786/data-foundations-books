-- Author-run proof only. This script assumes a disposable learner namespace.
DO $$
BEGIN
    ASSERT (SELECT count(*) FROM de_ops.delivery_baseline WHERE scenario='reference' AND coverage='MISSING_SLICE') = 0;
    ASSERT (SELECT array_agg(store_id ORDER BY store_id) FROM de_ops.delivery_baseline WHERE scenario='missing_slice' AND coverage='MISSING_SLICE') = ARRAY['S003'];
END $$;
CALL de_ops.build_orders_preview();
DO $$
BEGIN
    ASSERT (SELECT decision FROM de_ops.preview_attempts ORDER BY attempt DESC LIMIT 1) = 'PUBLISHED';
    ASSERT (SELECT count(*) FROM de_serving.orders_preview) = 32;
    ASSERT (SELECT pg_typeof(charged_amount)::text FROM de_serving.orders_preview LIMIT 1) = 'numeric';
END $$;
CALL de_ops.build_orders_preview('S003');
DO $$
BEGIN
    ASSERT (SELECT decision FROM de_ops.preview_attempts ORDER BY attempt DESC LIMIT 1) = 'HELD';
    ASSERT (SELECT count(*) FROM de_staging.orders_preview_candidate) = 27;
    ASSERT (SELECT count(*) FROM de_serving.orders_preview) = 32;
    ASSERT (SELECT count(*) FROM de_serving.orders_preview WHERE store_id='S003') = 5;
END $$;
CALL de_ops.build_orders_preview();
DO $$
BEGIN
    ASSERT (SELECT decision FROM de_ops.preview_attempts ORDER BY attempt DESC LIMIT 1) = 'PUBLISHED';
    ASSERT (SELECT count(*) FROM de_serving.orders_preview) = 32;
END $$;
SELECT scenario,staged_orders,missing_slices,decision FROM de_ops.preview_attempts ORDER BY attempt;
