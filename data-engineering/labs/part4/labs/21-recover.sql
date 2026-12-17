-- Chapters 21–22 own their work tables; no rewrites of prior chapter releases.
CREATE TABLE de_ops.ch21_runs (
    attempt text PRIMARY KEY, date_from date NOT NULL, date_before date NOT NULL,
    outcome text NOT NULL, expected_lines bigint NOT NULL, staged_lines bigint NOT NULL,
    outside_unchanged boolean NOT NULL
);
CREATE TABLE de_serving.ch21_live (LIKE de_serving.ch11_order_lines INCLUDING ALL);
CREATE TABLE de_staging.ch21_repair (LIKE de_serving.ch11_order_lines INCLUDING ALL);
INSERT INTO de_serving.ch21_live SELECT * FROM de_serving.ch11_order_lines;

CREATE FUNCTION de_ops.ch21_digest(lo date,hi date,want_outside boolean)
RETURNS text LANGUAGE sql STABLE AS $$
 SELECT encode(sha256(convert_to(
    coalesce(jsonb_agg(to_jsonb(x) ORDER BY business_date,order_id,line_number),'[]')::text,'UTF8'
  )),'hex')
 FROM de_serving.ch21_live x
 WHERE ((business_date>=lo AND business_date<hi) IS DISTINCT FROM want_outside);
$$;

CREATE PROCEDURE de_ops.ch21_repair(attempt text,lo date,hi date,simulate_failure boolean)
LANGUAGE plpgsql AS $$
DECLARE total bigint; n bigint; previous text; before_outside text; decision text;
BEGIN
    IF lo>=hi OR lo<DATE '2025-11-03' OR hi>DATE '2025-11-08' THEN
        RAISE EXCEPTION 'Repair interval outside the five-day teaching copy';
    END IF;
    LOCK TABLE de_staging.ch21_repair IN SHARE MODE;
    LOCK TABLE de_serving.ch21_live IN SHARE ROW EXCLUSIVE MODE;
    previous:=de_ops.ch21_digest(lo,hi,false);
    before_outside:=de_ops.ch21_digest(lo,hi,true);
    SELECT count(*) INTO total FROM de_ops.ch11_expected_lines WHERE business_date>=lo AND business_date<hi;
    SELECT count(*) INTO n FROM de_staging.ch21_repair;
    IF total=0 OR n<>total OR EXISTS(
      WITH expected AS (
        SELECT * FROM de_ops.ch11_expected_lines WHERE business_date>=lo AND business_date<hi
      )
      (SELECT * FROM expected EXCEPT ALL SELECT * FROM de_staging.ch21_repair)
      UNION ALL
      (SELECT * FROM de_staging.ch21_repair EXCEPT ALL SELECT * FROM expected)
    ) THEN
        decision:='HELD_INCOMPLETE';
    ELSE
        BEGIN
            DELETE FROM de_serving.ch21_live WHERE business_date>=lo AND business_date<hi;
            INSERT INTO de_serving.ch21_live SELECT * FROM de_staging.ch21_repair;
            IF simulate_failure THEN
                RAISE SQLSTATE 'P0021' USING MESSAGE='Deliberate post-write training failure';
            END IF;
            decision:='RECOVERED';
        EXCEPTION WHEN SQLSTATE 'P0021' THEN
            -- The subtransaction rolls back both writes before recording this outcome.
            decision:='HELD_ROLLBACK';
        END;
    END IF;
    IF decision<>'RECOVERED' AND previous<>de_ops.ch21_digest(lo,hi,false) THEN
        RAISE EXCEPTION 'Held repair changed the active partition';
    END IF;
    IF before_outside<>de_ops.ch21_digest(lo,hi,true) THEN
        RAISE EXCEPTION 'Repair wrote outside its authorised window';
    END IF;
    INSERT INTO de_ops.ch21_runs VALUES(attempt,lo,hi,decision,total,n,true);
END;
$$;
