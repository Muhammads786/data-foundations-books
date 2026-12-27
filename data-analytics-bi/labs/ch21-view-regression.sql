-- Owner-only, disposable SBT practice database. Never run in production.
-- Each fault is rolled back; the stored learner view is the object under test.
BEGIN;
DO $$
DECLARE k bigint; original numeric; baseline record; actual record;
BEGIN
  SELECT * INTO baseline FROM bi_ops.close_readiness_log
    WHERE run_id='plus_7_days';
  IF baseline.snapshot_ready IS DISTINCT FROM TRUE THEN
    RAISE EXCEPTION 'Expected a ready baseline';
  END IF;
  SELECT order_id, goods_amount INTO STRICT k, original
    FROM clean.orders WHERE order_status='completed' AND NOT dq_future_ts
      AND order_ts_local >= '2025-12-01' AND order_ts_local < '2026-01-01'
      AND goods_amount IS NOT NULL AND created_at IS NOT NULL
    ORDER BY order_id LIMIT 1;
  -- Exception blocks are subtransactions: planted mutations roll back.
  BEGIN
    UPDATE clean.orders SET goods_amount=NULL WHERE order_id=k;
    SELECT * INTO actual FROM bi_ops.close_readiness_log
      WHERE run_id='plus_7_days';
    IF actual.snapshot_ready IS DISTINCT FROM FALSE OR actual.mismatched<1 THEN
      RAISE EXCEPTION 'NULL amount bypassed readiness';
    END IF;
    RAISE NOTICE 'PASS NULL source amount: hold, mismatched=%',actual.mismatched;
    RAISE SQLSTATE 'DF301';
  EXCEPTION WHEN SQLSTATE 'DF301' THEN NULL; END;
  BEGIN
    UPDATE clean.orders SET goods_amount=original+.01 WHERE order_id=k;
    SELECT * INTO actual FROM bi_ops.close_readiness_log WHERE run_id='plus_7_days';
    IF actual.snapshot_ready IS DISTINCT FROM FALSE OR actual.mismatched<1 THEN
      RAISE EXCEPTION 'one cent bypassed readiness';
    END IF;
    RAISE NOTICE 'PASS one cent: hold, mismatched=%',actual.mismatched;
    RAISE SQLSTATE 'DF301';
  EXCEPTION WHEN SQLSTATE 'DF301' THEN NULL; END;
  BEGIN
    UPDATE clean.orders SET order_ts_local=order_ts_local-interval '1 year' WHERE order_id=k;
    SELECT * INTO actual FROM bi_ops.close_readiness_log WHERE run_id='plus_7_days';
    IF actual.snapshot_ready IS DISTINCT FROM FALSE OR actual.mismatched<1 THEN
      RAISE EXCEPTION 'missing period order bypassed readiness';
    END IF;
    RAISE NOTICE 'PASS missing December source order: hold, mismatched=%',actual.mismatched;
    RAISE SQLSTATE 'DF301';
  EXCEPTION WHEN SQLSTATE 'DF301' THEN NULL; END;
  BEGIN
    UPDATE clean.orders SET created_at=NULL WHERE order_id=k;
    SELECT * INTO actual FROM bi_ops.close_readiness_log WHERE run_id='plus_7_days';
    IF actual.snapshot_ready IS DISTINCT FROM FALSE OR actual.unknown_arrival<1 THEN
      RAISE EXCEPTION 'unknown arrival bypassed readiness';
    END IF;
    RAISE NOTICE 'PASS unknown arrival: hold, unknown=%',actual.unknown_arrival;
    RAISE SQLSTATE 'DF301';
  EXCEPTION WHEN SQLSTATE 'DF301' THEN NULL; END;
  SELECT * INTO actual FROM bi_ops.close_readiness_log WHERE run_id='plus_7_days';
  IF actual IS DISTINCT FROM baseline THEN RAISE EXCEPTION 'baseline changed'; END IF;
  RAISE NOTICE 'PASS restored baseline: % orders, % goods, ready=%',
    actual.final_source_orders,actual.final_goods,actual.snapshot_ready;
END $$;
ROLLBACK;
