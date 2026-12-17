-- Copy already reflects the prior verified release.
CREATE TABLE de_ops.ch21_prior_digest AS
SELECT de_ops.ch21_digest(DATE '2025-11-04',DATE '2025-11-05',false) AS day,
       de_ops.ch21_digest(DATE '2025-11-04',DATE '2025-11-05',true) AS outside;
INSERT INTO de_staging.ch21_repair
SELECT * FROM de_ops.ch11_expected_lines WHERE business_date='2025-11-04'
ORDER BY order_id,line_number LIMIT 99;
CALL de_ops.ch21_repair('short-candidate','2025-11-04','2025-11-05',false);
INSERT INTO de_staging.ch21_repair
SELECT * FROM de_ops.ch11_expected_lines WHERE business_date='2025-11-04'
ON CONFLICT DO NOTHING;
CALL de_ops.ch21_repair('forced-rollback','2025-11-04','2025-11-05',true);
DO $$ BEGIN
  ASSERT (SELECT outcome FROM de_ops.ch21_runs WHERE attempt='short-candidate')='HELD_INCOMPLETE';
  ASSERT (SELECT outcome FROM de_ops.ch21_runs WHERE attempt='forced-rollback')='HELD_ROLLBACK';
  ASSERT (SELECT day FROM de_ops.ch21_prior_digest)=de_ops.ch21_digest('2025-11-04','2025-11-05',false);
END $$;
-- Simulate an already incomplete live partition for this isolated recovery copy only.
DELETE FROM de_serving.ch21_live WHERE (business_date,order_id,line_number) IN (
  SELECT business_date,order_id,line_number FROM de_serving.ch21_live
  WHERE business_date='2025-11-04' ORDER BY order_id,line_number LIMIT 1
);
CALL de_ops.ch21_repair('verified-repair','2025-11-04','2025-11-05',false);
DO $$ BEGIN
  ASSERT (SELECT outcome FROM de_ops.ch21_runs WHERE attempt='verified-repair')='RECOVERED';
  ASSERT (SELECT day FROM de_ops.ch21_prior_digest)=de_ops.ch21_digest('2025-11-04','2025-11-05',false);
  ASSERT (SELECT outside FROM de_ops.ch21_prior_digest)=de_ops.ch21_digest('2025-11-04','2025-11-05',true);
END $$;
SELECT attempt,outcome,expected_lines,staged_lines,outside_unchanged FROM de_ops.ch21_runs
ORDER BY CASE attempt WHEN 'short-candidate' THEN 1 WHEN 'forced-rollback' THEN 2
                      WHEN 'verified-repair' THEN 3 ELSE 4 END, attempt;
