-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p4_ch16.sql: Chapter 16, Measure flow with the four Kanban metrics and forecast with SLEs
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p4_ch16.sql
-- Time zone: every timestamp is converted with AT TIME ZONE 'Australia/Sydney',
-- so a session set to UTC (common in Google Colab) gives the same answers.
-- The work log is simulated (seed 2026). It teaches the method of measuring.

\set ON_ERROR_STOP on
\pset null '(none)'
\pset footer off

\echo '== Q1. Is the work log loaded?'
SELECT (SELECT count(*) FROM worklog.wl_team_members)  AS members,
       (SELECT count(*) FROM worklog.wl_sprints)       AS sprints,
       (SELECT count(*) FROM worklog.wl_tickets)       AS tickets,
       (SELECT count(*) FROM worklog.wl_blockers)      AS blockers,
       (SELECT count(*) FROM worklog.wl_time_entries)  AS time_entries;

\echo '== Q2. The four flow metrics for the run lane, 09:00 on Monday 17 November'
SELECT (SELECT count(*) FROM worklog.wl_tickets AS t
        WHERE t.lane = 'run'
          AND t.started_at <= TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
          AND coalesce(t.closed_at, 'infinity') > TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney') AS wip,
       (SELECT round(count(*) / 13.0, 1) FROM worklog.wl_tickets AS t
        WHERE t.lane = 'run' AND t.outcome_status = 'done'
          AND t.closed_at >= TIMESTAMP '2025-08-18 09:00' AT TIME ZONE 'Australia/Sydney'
          AND t.closed_at <  TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney') AS throughput_per_week,
       (SELECT round((percentile_cont(0.5) WITHIN GROUP (
                   ORDER BY extract(epoch FROM t.closed_at - t.started_at)))::numeric / 86400, 1)
        FROM worklog.wl_tickets AS t
        WHERE t.lane = 'run' AND t.outcome_status = 'done'
          AND t.closed_at >= TIMESTAMP '2025-08-18 09:00' AT TIME ZONE 'Australia/Sydney'
          AND t.closed_at <  TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney') AS middle_cycle_days,
       (SELECT round(max(extract(epoch FROM TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney' - t.started_at)) / 86400, 1)
        FROM worklog.wl_tickets AS t
        WHERE t.lane = 'run'
          AND t.started_at <= TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
          AND coalesce(t.closed_at, 'infinity') > TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney') AS oldest_age_days;

\echo '== Q2, part 2. The oldest ticket in progress'
SELECT t.ticket_id, t.title, t.class_of_service,
       round(extract(epoch FROM TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
                              - t.started_at) / 86400, 1)                    AS age_days
FROM worklog.wl_tickets AS t
WHERE t.lane = 'run'
  AND t.started_at <= TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
  AND coalesce(t.closed_at, 'infinity') > TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.started_at
LIMIT 1;

\echo '== Q3. Where is the queue? Middle wait and middle work time, standard tickets, to 17 November'
SELECT t.work_type,
       count(*)                                                            AS tickets,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM t.started_at - t.created_at)))::numeric / 86400, 1) AS days_before_start,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM t.closed_at - t.started_at)))::numeric / 86400, 1)  AS days_after_start
FROM worklog.wl_tickets AS t
WHERE t.lane = 'run'
  AND t.class_of_service = 'standard'
  AND t.outcome_status = 'done'
  AND t.closed_at < TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY t.work_type
ORDER BY days_before_start DESC;

\echo '== Q4. Access requests by the day they were asked for'
SELECT CASE WHEN extract(isodow FROM t.created_at AT TIME ZONE 'Australia/Sydney') <= 3
            THEN '1 Monday to Wednesday' ELSE '2 Thursday or Friday' END    AS asked_on,
       count(*)                                                            AS requests,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM t.started_at - t.created_at)))::numeric / 86400, 1) AS days_before_start,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM t.closed_at - t.started_at)))::numeric / 3600, 1)   AS hours_after_start
FROM worklog.wl_tickets AS t
WHERE t.work_type = 'access_request'
  AND t.class_of_service = 'standard'
  AND t.outcome_status = 'done'
  AND t.closed_at < TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY 1
ORDER BY 1;

\echo '== Q5. On which weekdays does the Data Steward log time? To 14 November'
SELECT to_char(e.work_date, 'Dy')                 AS weekday,
       count(DISTINCT e.work_date)                AS days_worked
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_team_members AS m USING (member_id)
WHERE m.role = 'Data Steward'
  AND e.work_date <= DATE '2025-11-14'
GROUP BY 1, extract(isodow FROM e.work_date)
ORDER BY extract(isodow FROM e.work_date);

\echo '== Q6. A service level expectation: standard tickets finished in the last 13 weeks'
WITH done AS (
    SELECT extract(epoch FROM t.closed_at - t.started_at) / 86400 AS cycle_days,
           extract(epoch FROM t.closed_at - t.created_at) / 86400 AS asked_days
    FROM worklog.wl_tickets AS t
    WHERE t.lane = 'run'
      AND t.class_of_service = 'standard'
      AND t.outcome_status = 'done'
      AND t.closed_at >= TIMESTAMP '2025-08-18 09:00' AT TIME ZONE 'Australia/Sydney'
      AND t.closed_at <  TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
)
SELECT p AS chance,
       (SELECT count(*) FROM done)                                                          AS tickets,
       round((SELECT percentile_cont(p) WITHIN GROUP (ORDER BY cycle_days) FROM done)::numeric, 1) AS days_from_start,
       round((SELECT percentile_cont(p) WITHIN GROUP (ORDER BY asked_days) FROM done)::numeric, 1) AS days_from_asking
FROM (VALUES (0.50), (0.85), (0.95)) AS v (p)
ORDER BY p;

\echo '== Q7. The open standard tickets, oldest first, against seven days'
SELECT t.ticket_id,
       t.title,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS asked,
       round(extract(epoch FROM TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
                              - t.created_at) / 86400, 1)                    AS days_since_asked,
       CASE WHEN t.started_at <= TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
            THEN 'yes' ELSE 'no' END                                         AS started,
       CASE WHEN TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney' - t.created_at > INTERVAL '7 days' THEN 'past it'
            WHEN TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney' - t.created_at > INTERVAL '5 days' THEN 'close'
            ELSE 'fine' END                                                  AS against_the_sle
FROM worklog.wl_tickets AS t
WHERE t.lane = 'run'
  AND t.class_of_service = 'standard'
  AND t.created_at <= TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
  AND coalesce(t.closed_at, 'infinity') > TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.created_at;

\echo '== Q8. How many run-lane tickets does the team finish in two weeks?'
WITH weeks AS (
    SELECT w::date AS week_start,
           (SELECT count(*) FROM worklog.wl_tickets AS t
            WHERE t.lane = 'run' AND t.outcome_status = 'done'
              AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date BETWEEN w::date AND w::date + 6) AS finished
    FROM generate_series(TIMESTAMP '2025-08-18', TIMESTAMP '2025-11-10', INTERVAL '7 days') AS w
), pairs AS (
    SELECT finished,
           finished + lead(finished) OVER (ORDER BY week_start) AS two_weeks
    FROM weeks
)
SELECT min(finished)                                  AS fewest_in_a_week,
       max(finished)                                  AS most_in_a_week,
       count(two_weeks)                               AS two_week_periods,
       min(two_weeks)                                 AS fewest_in_two_weeks,
       count(*) FILTER (WHERE two_weeks >= 13)        AS periods_with_13_or_more
FROM pairs;

\echo '== Q9. Keep score: standard tickets asked for from 17 November to 12 December'
SELECT count(*)                                                                AS asked,
       count(*) FILTER (WHERE outcome_status = 'cancelled')                    AS cancelled,
       count(*) FILTER (WHERE outcome_status = 'done')                         AS finished,
       count(*) FILTER (WHERE outcome_status = 'done'
                          AND closed_at - created_at <= INTERVAL '7 days')     AS within_seven_days,
       round(100.0 * count(*) FILTER (WHERE outcome_status = 'done'
                          AND closed_at - created_at <= INTERVAL '7 days')
             / count(*) FILTER (WHERE outcome_status <> 'cancelled'), 1)       AS pct
FROM worklog.wl_tickets
WHERE lane = 'run'
  AND class_of_service = 'standard'
  AND created_at >= TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
  AND created_at <  TIMESTAMP '2025-12-13 00:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Q10. What became of the 13 open tickets?'
SELECT count(*)                                                                AS open_on_17_november,
       count(*) FILTER (WHERE closed_at < TIMESTAMP '2025-12-01 00:00' AT TIME ZONE 'Australia/Sydney') AS closed_in_two_weeks,
       to_char(max(closed_at) AT TIME ZONE 'Australia/Sydney', 'DD Mon')           AS last_one,
       (array_agg(ticket_id ORDER BY closed_at DESC))[1]                       AS which
FROM worklog.wl_tickets
WHERE lane = 'run'
  AND created_at <= TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
  AND coalesce(closed_at, 'infinity') > TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Q10, part 2. What held up the last one?'
SELECT b.ticket_id, b.blocker_type, b.owner_team,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon HH24:MI')    AS stopped,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon HH24:MI')  AS cleared
FROM worklog.wl_blockers AS b
WHERE b.ticket_id = 'DT-0593';

\echo '== Check for DF8-16-A. An expectation for each class, last 13 weeks, days from asking'
SELECT t.class_of_service,
       count(*)                                                                AS tickets,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM t.closed_at - t.created_at)))::numeric / 86400, 1)  AS half,
       round((percentile_cont(0.85) WITHIN GROUP (
           ORDER BY extract(epoch FROM t.closed_at - t.created_at)))::numeric / 86400, 1) AS pct_85
FROM worklog.wl_tickets AS t
WHERE t.lane = 'run'
  AND t.outcome_status = 'done'
  AND t.closed_at >= TIMESTAMP '2025-08-18 09:00' AT TIME ZONE 'Australia/Sydney'
  AND t.closed_at <  TIMESTAMP '2025-11-17 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY t.class_of_service
ORDER BY pct_85;
