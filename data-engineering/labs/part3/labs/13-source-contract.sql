CREATE TABLE IF NOT EXISTS de_ops.contract_versions (
    feed text NOT NULL, version integer NOT NULL, promise text NOT NULL,
    PRIMARY KEY (feed, version)
);

INSERT INTO de_ops.contract_versions VALUES
    ('orders',1,'Positive integer order_id and AUD currency'),
    ('web_events',1,'Non-blank string event_id and event_type'),
    ('web_events',2,'Same keys as v1, optional source_app may be present'),
    ('reviews',1,'Non-blank string review_id and integer rating 1 to 5')
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS de_ops.ch13_contract_input (
    case_id text PRIMARY KEY, feed text NOT NULL, version integer NOT NULL,
    payload jsonb NOT NULL, expected text NOT NULL
);

CREATE OR REPLACE VIEW de_ops.ch13_contract_checked AS
SELECT i.case_id, i.feed, i.version,
    CASE
        WHEN v.version IS NULL THEN 'UNSUPPORTED_VERSION'
        WHEN i.feed = 'orders' AND (
             jsonb_typeof(payload->'order_id') IS DISTINCT FROM 'number'
             OR payload->>'order_id' !~ '^[1-9][0-9]*$')
             THEN 'ORDER_ID_REQUIRED'
        WHEN i.feed = 'orders' AND payload->>'currency' IS DISTINCT FROM 'AUD'
             THEN 'CURRENCY_NOT_AUD'
        WHEN i.feed = 'web_events' AND (
             jsonb_typeof(payload->'event_id') IS DISTINCT FROM 'string'
             OR btrim(payload->>'event_id') = '') THEN 'EVENT_ID_REQUIRED'
        WHEN i.feed = 'web_events' AND (
             jsonb_typeof(payload->'event_type') IS DISTINCT FROM 'string'
             OR btrim(payload->>'event_type') = '') THEN 'EVENT_TYPE_REQUIRED'
        WHEN i.feed = 'reviews' AND (
             jsonb_typeof(payload->'review_id') IS DISTINCT FROM 'string'
             OR btrim(payload->>'review_id') = '') THEN 'REVIEW_ID_REQUIRED'
        WHEN i.feed = 'reviews' AND (
             jsonb_typeof(payload->'rating') IS DISTINCT FROM 'number'
             OR payload->>'rating' !~ '^-?[0-9]+$') THEN 'RATING_NOT_INTEGER'
        WHEN i.feed = 'reviews' AND payload->>'rating' !~ '^[1-5]$'
             THEN 'RATING_OUT_OF_RANGE'
        ELSE 'ACCEPT'
    END AS reason
FROM de_ops.ch13_contract_input i
LEFT JOIN de_ops.contract_versions v USING (feed, version);

CREATE TABLE IF NOT EXISTS de_ops.contract_results (
    run_id text NOT NULL, engine text NOT NULL CHECK (engine IN ('sql','spark')),
    case_id text NOT NULL, feed text NOT NULL, version integer NOT NULL,
    reason text NOT NULL, PRIMARY KEY (run_id, engine, case_id)
);
