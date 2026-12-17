-- Chapter 10: the transport schema version, not the event date, selects the parsing rule.
CREATE OR REPLACE VIEW de_ops.ch10_event_inputs AS
WITH matched AS (
    SELECT event AS payload,
           row_number() OVER(PARTITION BY event->>'schema_version' ORDER BY event->>'event_id') AS n
    FROM raw.web_events
    WHERE (event->>'schema_version'='1' AND event->'properties'?'product_id')
       OR (event->>'schema_version'='2' AND event->'properties'?'item_id')
), examples AS (SELECT payload FROM matched WHERE n<=4)
SELECT payload->>'event_id' AS record_id,payload,'raw.web_events'::text AS origin FROM examples
UNION ALL
SELECT id,payload,'fixture:ch10'
FROM (VALUES
 ('edge-unknown','{"schema_version":99,"properties":{"item_id":13}}'::jsonb),
 ('edge-conflict','{"schema_version":2,"properties":{"item_id":13,"product_id":14},"consent":null}'::jsonb),
 ('edge-null-consent','{"schema_version":2,"properties":{"item_id":13},"consent":null}'::jsonb),
 ('edge-non-product','{"schema_version":2,"event_type":"page_view","properties":{}}'::jsonb),
 ('edge-invalid-id','{"schema_version":1,"properties":{"product_id":"bad"}}'::jsonb)
) f(id,payload);

CREATE OR REPLACE VIEW de_ops.ch10_decisions AS
WITH decoded AS (
    SELECT *,
           payload->>'schema_version' AS version,
           payload->'properties'->'product_id' AS old_id,
           payload->'properties'->'item_id' AS new_id,
           CASE WHEN NOT(payload?'consent') THEN 'ABSENT'
                WHEN payload->'consent'='null'::jsonb THEN 'EXPLICIT_NULL'
                ELSE 'PRESENT' END AS consent_presence
    FROM de_ops.ch10_event_inputs
), chosen AS (
    SELECT *,CASE version WHEN '1' THEN old_id WHEN '2' THEN new_id END AS expected_id,
           CASE version WHEN '1' THEN new_id WHEN '2' THEN old_id END AS other_id
    FROM decoded
)
SELECT record_id,origin,version,consent_presence,
       CASE WHEN expected_id::text ~ '^[1-9][0-9]{0,8}$' THEN expected_id::text::integer END AS product_key,
       CASE WHEN version IS NULL OR version NOT IN('1','2') THEN 'UNKNOWN_VERSION'
            WHEN expected_id IS NOT NULL AND other_id IS NOT NULL AND expected_id IS DISTINCT FROM other_id THEN 'CONFLICTING_IDS'
            WHEN expected_id IS NULL AND other_id IS NOT NULL THEN 'WRONG_FIELD_FOR_VERSION'
            WHEN expected_id IS NOT NULL AND NOT(expected_id::text ~ '^[1-9][0-9]{0,8}$') THEN 'INVALID_PRODUCT_ID'
            WHEN consent_presence='PRESENT' AND jsonb_typeof(payload->'consent')<>'object' THEN 'INVALID_CONSENT_SHAPE'
            ELSE 'ACCEPT' END AS decision,
       payload
FROM chosen;
CREATE OR REPLACE VIEW de_staging.web_events_typed AS
SELECT record_id,origin,version,consent_presence,product_key FROM de_ops.ch10_decisions WHERE decision='ACCEPT';
CREATE OR REPLACE VIEW de_quarantine.web_schema AS
SELECT record_id,origin,version,decision,payload FROM de_ops.ch10_decisions WHERE decision<>'ACCEPT';
CREATE OR REPLACE VIEW de_ops.ch10_review_contract AS
SELECT review->>'review_id' AS review_id, review->>'rating' AS rating,review->>'review_ts' AS review_ts
FROM raw.reviews ORDER BY review->>'review_id' LIMIT 4;
