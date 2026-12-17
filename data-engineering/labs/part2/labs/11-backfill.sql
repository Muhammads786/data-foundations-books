-- Chapter 11. Window 4–6 November is [2025-11-04, 2025-11-07).
CREATE OR REPLACE VIEW de_ops.ch11_expected_lines AS
SELECT o.order_ts_local::date AS business_date,i.order_id,i.line_number,i.quantity,
       i.unit_price::numeric(10,2) AS unit_price,i.line_total::numeric(12,2) AS line_total
FROM clean.orders o JOIN raw.order_items i USING(order_id)
WHERE o.order_ts_local>=timestamp '2025-11-03' AND o.order_ts_local<timestamp '2025-11-08';
CREATE TABLE IF NOT EXISTS de_staging.order_backfill (
    business_date date NOT NULL,order_id bigint NOT NULL,line_number integer NOT NULL,
    quantity integer NOT NULL,unit_price numeric(10,2) NOT NULL,line_total numeric(12,2) NOT NULL,
    PRIMARY KEY(business_date,order_id,line_number)
);
CREATE TABLE IF NOT EXISTS de_serving.ch11_order_lines (LIKE de_staging.order_backfill INCLUDING ALL);
CREATE TABLE IF NOT EXISTS de_ops.ch11_state (id boolean PRIMARY KEY CHECK(id));
WITH seed AS (INSERT INTO de_ops.ch11_state VALUES(true) ON CONFLICT DO NOTHING RETURNING id),
removed AS (SELECT business_date,order_id,line_number FROM de_ops.ch11_expected_lines
            WHERE business_date=date '2025-11-05' ORDER BY order_id,line_number LIMIT 1)
INSERT INTO de_serving.ch11_order_lines SELECT v.* FROM seed CROSS JOIN (
    SELECT e.* FROM de_ops.ch11_expected_lines e
    WHERE NOT EXISTS(SELECT 1 FROM removed r
       WHERE (e.business_date,e.order_id,e.line_number)=(r.business_date,r.order_id,r.line_number))
    UNION ALL SELECT date '2025-11-05',-1,1,1,0::numeric(10,2),0::numeric(12,2)
) v;

CREATE TABLE IF NOT EXISTS de_ops.backfill_manifest (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_day date NOT NULL,to_day_exclusive date NOT NULL,
    decision text NOT NULL,staged_rows bigint NOT NULL,
    removed_keys bigint NOT NULL,outside_before text NOT NULL,outside_after text NOT NULL
);
CREATE OR REPLACE FUNCTION de_ops.ch11_outside_digest(from_day date,to_day date)
RETURNS text LANGUAGE sql STABLE AS $$
    SELECT encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(v)
                    ORDER BY business_date,order_id,line_number),'[]'::jsonb)::text,'UTF8')),'hex')
    FROM de_serving.ch11_order_lines v WHERE business_date<from_day OR business_date>=to_day
$$;
CREATE OR REPLACE PROCEDURE de_ops.ch11_publish(from_day date,to_day date)
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE old_outside text; new_outside text; stage_n bigint; stale bigint;
BEGIN
    IF from_day<date '2025-11-03' OR to_day>date '2025-11-08' OR from_day>=to_day THEN
        RAISE EXCEPTION 'Window is outside the bounded training feed or empty';
    END IF;
    LOCK TABLE de_staging.order_backfill IN SHARE MODE;
    LOCK TABLE de_serving.ch11_order_lines IN SHARE ROW EXCLUSIVE MODE;
    old_outside:=de_ops.ch11_outside_digest(from_day,to_day);
    SELECT count(*) INTO stage_n FROM de_staging.order_backfill;
    IF stage_n=0 OR EXISTS(
        WITH expected AS (
            SELECT * FROM de_ops.ch11_expected_lines WHERE business_date>=from_day AND business_date<to_day
        )
        (SELECT * FROM expected EXCEPT SELECT * FROM de_staging.order_backfill)
        UNION ALL
        (SELECT * FROM de_staging.order_backfill EXCEPT SELECT * FROM expected)
    ) THEN
        INSERT INTO de_ops.backfill_manifest
            (from_day,to_day_exclusive,decision,staged_rows,removed_keys,outside_before,outside_after)
        VALUES(from_day,to_day,'HELD',stage_n,0,old_outside,old_outside);
        RETURN;
    END IF;
    SELECT count(*) INTO stale FROM de_serving.ch11_order_lines v
    WHERE v.business_date>=from_day AND v.business_date<to_day AND NOT EXISTS(
        SELECT 1 FROM de_staging.order_backfill c
        WHERE (c.business_date,c.order_id,c.line_number)=(v.business_date,v.order_id,v.line_number));
    DELETE FROM de_serving.ch11_order_lines WHERE business_date>=from_day AND business_date<to_day;
    INSERT INTO de_serving.ch11_order_lines SELECT * FROM de_staging.order_backfill;
    new_outside:=de_ops.ch11_outside_digest(from_day,to_day);
    IF new_outside IS DISTINCT FROM old_outside THEN RAISE EXCEPTION 'Outside-window rows changed'; END IF;
    INSERT INTO de_ops.backfill_manifest
        (from_day,to_day_exclusive,decision,staged_rows,removed_keys,outside_before,outside_after)
    VALUES(from_day,to_day,'PUBLISHED',stage_n,stale,old_outside,new_outside);
END $$;
