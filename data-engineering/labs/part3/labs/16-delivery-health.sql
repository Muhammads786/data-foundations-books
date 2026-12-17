CREATE TABLE IF NOT EXISTS de_ops.ch16_observations (
    business_date date PRIMARY KEY,
    producer_closed boolean NOT NULL,
    producer_count bigint NOT NULL CHECK (producer_count >= 0),
    run_recorded boolean NOT NULL,
    checks_passed boolean NOT NULL,
    served_rows bigint NOT NULL CHECK (served_rows >= 0)
);
CREATE OR REPLACE VIEW de_ops.delivery_health AS
SELECT business_date, producer_count, served_rows,
       CASE WHEN NOT producer_closed THEN 'AWAITING_SOURCE'
            WHEN NOT run_recorded THEN 'MISSING_RUN'
            WHEN NOT checks_passed THEN 'CHECK_FAILED'
            WHEN served_rows < producer_count THEN 'SHORT_BATCH'
            WHEN served_rows > producer_count THEN 'EXCESS_ROWS'
            WHEN producer_count = 0 THEN 'VERIFIED_EMPTY'
            ELSE 'COMPLETE'
       END AS outcome
FROM de_ops.ch16_observations;

CREATE TABLE IF NOT EXISTS de_ops.alerts (
    feed text NOT NULL,
    business_date date NOT NULL,
    reason text NOT NULL,
    observed_at timestamptz NOT NULL,
    PRIMARY KEY (feed, business_date, reason)
);

CREATE OR REPLACE PROCEDURE de_ops.ch16_record_alerts(observed_at timestamptz)
LANGUAGE SQL AS $$
    INSERT INTO de_ops.alerts
    SELECT 'orders', business_date, outcome, observed_at
    FROM de_ops.delivery_health
    WHERE outcome IN ('MISSING_RUN','CHECK_FAILED','SHORT_BATCH','EXCESS_ROWS')
    ON CONFLICT DO NOTHING;
$$;
