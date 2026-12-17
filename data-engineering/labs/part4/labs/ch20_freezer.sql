CREATE TABLE de_ops.ch20_input (
    device_id text, reading_ts timestamptz, temp double precision,
    unit text, received_ts timestamptz, device_type text, target double precision
);
CREATE TABLE de_ops.freezer_alerts (
    device_id text NOT NULL, streak_start timestamptz NOT NULL,
    confirmed_at timestamptz NOT NULL,
    PRIMARY KEY (device_id,streak_start)
);
CREATE VIEW de_ops.ch20_classified AS
SELECT *,
       CASE WHEN received_ts<reading_ts THEN 'CLOCK_INVERSION'
            WHEN received_ts-reading_ts>interval '30 minutes' THEN 'LATE'
            WHEN temp=-999 OR unit NOT IN ('C','F') THEN 'INVALID_READING'
            ELSE 'ACCEPT' END AS disposition
FROM de_ops.ch20_input;
CREATE VIEW de_ops.ch20_sql_alerts AS
WITH seen AS (
  SELECT DISTINCT device_id,reading_ts
  FROM de_ops.ch20_classified
  WHERE disposition='ACCEPT' AND device_type='freezer'
    AND CASE WHEN unit='F' THEN (temp-32)*5/9 ELSE temp END > target+7
), streaks AS (
  SELECT device_id,reading_ts,
         reading_ts - row_number() OVER (PARTITION BY device_id ORDER BY reading_ts)*interval '15 minutes' AS run
  FROM seen
)
SELECT device_id,min(reading_ts) AS streak_start,min(reading_ts)+interval '45 minutes' AS confirmed_at
FROM streaks GROUP BY device_id,run HAVING count(*)>=4;
