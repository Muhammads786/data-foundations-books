DO $$ BEGIN
   ASSERT (SELECT decision FROM de_staging.order_clock WHERE record_id='edge-gap')='NONEXISTENT_WALL_TIME';
   ASSERT (SELECT decision FROM de_staging.order_clock WHERE record_id='edge-fold')='AMBIGUOUS_WALL_TIME';
   ASSERT (SELECT choice_count FROM de_staging.order_clock WHERE record_id='edge-fold')=2;
   ASSERT (SELECT utc_wall FROM de_staging.order_clock WHERE record_id='edge-normal')=timestamp '2025-10-04 16:30';
   ASSERT (SELECT business_date FROM de_staging.order_clock WHERE record_id='edge-normal')=date '2025-10-05';
   ASSERT (SELECT count(*) FROM de_ops.ch10_event_inputs)=13;
   ASSERT (SELECT product_key=13 AND consent_presence='EXPLICIT_NULL' FROM de_staging.web_events_typed WHERE record_id='edge-null-consent');
   ASSERT EXISTS(SELECT 1 FROM de_staging.web_events_typed WHERE record_id='edge-non-product' AND product_key IS NULL);
   ASSERT (SELECT decision FROM de_quarantine.web_schema WHERE record_id='edge-unknown')='UNKNOWN_VERSION';
   ASSERT (SELECT decision FROM de_quarantine.web_schema WHERE record_id='edge-conflict')='CONFLICTING_IDS';
   ASSERT (SELECT decision FROM de_quarantine.web_schema WHERE record_id='edge-invalid-id')='INVALID_PRODUCT_ID';
   ASSERT (SELECT count(*) FROM de_ops.ch10_review_contract)=4;
END $$;
SELECT record_id,source_wall,source_zone,utc_wall,business_date,decision FROM de_staging.order_clock ORDER BY record_id;
SELECT decision,count(*) FROM de_ops.ch10_decisions GROUP BY decision ORDER BY decision;
