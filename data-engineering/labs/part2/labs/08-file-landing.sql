-- Chapter 8. Source record identifiers are line numbers for the sealed text files.
CREATE TABLE IF NOT EXISTS de_landing.ch08_text_records (
    file_name text NOT NULL, physical_line integer NOT NULL, raw_record text NOT NULL,
    csv_first_field text, csv_shape_ok boolean,
    PRIMARY KEY(file_name,physical_line)
);
CREATE TABLE IF NOT EXISTS de_ops.file_manifest (
    engine text NOT NULL, file_name text NOT NULL, media_type text NOT NULL,
    file_sha256 text NOT NULL, byte_size bigint NOT NULL,
    source_records bigint NOT NULL, accepted bigint NOT NULL, rejected bigint NOT NULL,
    PRIMARY KEY(engine,file_name), CHECK(source_records=accepted+rejected)
);
CREATE OR REPLACE FUNCTION de_ops.ch08_try_json(raw_text text)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
    RETURN raw_text::jsonb;
EXCEPTION WHEN invalid_text_representation OR untranslatable_character THEN
    RETURN NULL;
END $$;
CREATE OR REPLACE VIEW de_ops.ch08_sql_parsed AS
WITH parsed AS (
  SELECT *,CASE WHEN file_name LIKE '%.jsonl' THEN de_ops.ch08_try_json(raw_record) END AS payload
  FROM de_landing.ch08_text_records
)
SELECT file_name,physical_line,
       CASE WHEN file_name='orders.csv' AND csv_shape_ok AND csv_first_field ~ '^[0-9]{1,18}$' THEN csv_first_field
            WHEN file_name='web_events.jsonl' AND jsonb_typeof(payload->'event_id')='string' THEN payload->>'event_id'
            WHEN file_name='reviews.jsonl' AND jsonb_typeof(payload->'review_id')='string' THEN payload->>'review_id'
       END AS source_key, raw_record
FROM parsed;
CREATE OR REPLACE VIEW de_quarantine.ch08_rejected_text AS
SELECT file_name,physical_line,raw_record,'MALFORMED_OR_MISSING_KEY'::text AS reason
FROM de_ops.ch08_sql_parsed WHERE source_key IS NULL;
