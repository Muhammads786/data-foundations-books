-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p2_ch08.sql: Chapter 8, Size uncertain data work and forecast from past throughput
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p2_ch08.sql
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

\echo '== Q2. How much effort did past source profiling take? Finished before 4 August'
SELECT count(*)                                                      AS cards,
       min(hours)                                                    AS smallest,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY hours)::numeric, 2) AS middle,
       max(hours)                                                    AS largest
FROM (
    SELECT t.ticket_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.work_type = 'discovery'
      AND t.outcome_status = 'done'
      AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date < DATE '2025-08-04'
    GROUP BY t.ticket_id
) AS d;

\echo '== Q3. A small exploratory question: does a busy run lane predict a poor sprint?'
WITH sprint AS (
    SELECT s.sprint_id,
           100.0 * s.completed_items / s.planned_items              AS completed_pct,
           100.0 * sum(e.hours) FILTER (WHERE e.lane = 'run') / sum(e.hours) AS run_pct
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e
      ON e.work_date BETWEEN s.start_date AND s.end_date
    GROUP BY s.sprint_id
)
SELECT round(corr(run_pct, completed_pct) FILTER (WHERE sprint_id <= 15)::numeric, 2)
                                                   AS first_15_sprints,
       round(corr(run_pct, completed_pct)::numeric, 2) AS all_24_sprints
FROM sprint;

\echo '== Q4. How many planned cards were left on the morning of 4 August?'
SELECT (SELECT count(*) FROM worklog.wl_tickets
         WHERE sprint_id <= 15
           AND closed_at >= TIMESTAMP '2025-08-04 09:00' AT TIME ZONE 'Australia/Sydney') AS still_open,
       (SELECT sum(planned_items) FROM worklog.wl_sprints
         WHERE sprint_id BETWEEN 16 AND 18)                                              AS next_three_goals,
       (SELECT count(*) FROM worklog.wl_tickets
         WHERE sprint_id <= 15
           AND closed_at >= TIMESTAMP '2025-08-04 09:00' AT TIME ZONE 'Australia/Sydney')
     + (SELECT sum(planned_items) FROM worklog.wl_sprints
         WHERE sprint_id BETWEEN 16 AND 18)                                              AS cards_left;

\echo '== Q5. Throughput: planned cards finished in each of the last eight sprints'
WITH history AS (
    SELECT s.sprint_id, count(*) AS finished
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_tickets AS t
      ON (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
         BETWEEN s.start_date AND s.end_date
    WHERE t.lane = 'project'
      AND t.outcome_status = 'done'
      AND s.sprint_id BETWEEN 8 AND 15
    GROUP BY s.sprint_id
)
SELECT sprint_id AS sprint, finished
FROM history
ORDER BY sprint_id;

\echo '== Q6, part 1. How likely are 31 finished cards in three sprints?'
WITH history AS (
    SELECT s.sprint_id, count(*) AS finished
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_tickets AS t
      ON (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
         BETWEEN s.start_date AND s.end_date
    WHERE t.lane = 'project'
      AND t.outcome_status = 'done'
      AND s.sprint_id BETWEEN 8 AND 15
    GROUP BY s.sprint_id
), three AS (
    SELECT a.finished + b.finished + c.finished AS total
    FROM history AS a
    CROSS JOIN history AS b
    CROSS JOIN history AS c
)
SELECT count(*)                                                    AS futures,
       count(*) FILTER (WHERE total >= 31)                         AS enough,
       round(100.0 * count(*) FILTER (WHERE total >= 31) / count(*), 1) AS pct_enough
FROM three;

\echo '== Q6, part 2. The same question for two, three and four sprints'
WITH history AS (
    SELECT s.sprint_id, count(*) AS finished
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_tickets AS t
      ON (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
         BETWEEN s.start_date AND s.end_date
    WHERE t.lane = 'project'
      AND t.outcome_status = 'done'
      AND s.sprint_id BETWEEN 8 AND 15
    GROUP BY s.sprint_id
), two AS (
    SELECT a.finished + b.finished AS total
    FROM history AS a CROSS JOIN history AS b
), three AS (
    SELECT two.total + c.finished AS total
    FROM two CROSS JOIN history AS c
), four AS (
    SELECT three.total + d.finished AS total
    FROM three CROSS JOIN history AS d
), futures AS (
    SELECT 2 AS sprints, total FROM two
    UNION ALL SELECT 3, total FROM three
    UNION ALL SELECT 4, total FROM four
)
SELECT sprints,
       count(*)                                                    AS combinations,
       min(total)                                                  AS fewest_cards,
       max(total)                                                  AS most_cards,
       count(*) FILTER (WHERE total >= 31)                         AS enough,
       round(100.0 * count(*) FILTER (WHERE total >= 31) / count(*), 1) AS pct_enough
FROM futures
GROUP BY sprints
ORDER BY sprints;

\echo '== Q7. What happened next?'
SELECT s.sprint_id AS sprint,
       count(*) FILTER (WHERE t.outcome_status = 'done')      AS finished,
       count(*) FILTER (WHERE t.outcome_status = 'cancelled') AS cancelled
FROM worklog.wl_sprints AS s
JOIN worklog.wl_tickets AS t
  ON (t.closed_at AT TIME ZONE 'Australia/Sydney')::date BETWEEN s.start_date AND s.end_date
WHERE t.lane = 'project'
  AND s.sprint_id BETWEEN 16 AND 18
GROUP BY s.sprint_id
ORDER BY s.sprint_id;

\echo '== Q8. When was the last of the 31 cards closed?'
SELECT count(*) FILTER (WHERE (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
                              > DATE '2025-09-14')                          AS left_after_sprint_18,
       to_char(max(t.closed_at) AT TIME ZONE 'Australia/Sydney', 'DD Mon')  AS last_card_closed
FROM worklog.wl_tickets AS t
WHERE t.sprint_id BETWEEN 16 AND 18;

\echo '== Q9. What happened to the supplier profiling card and the scorecard?'
SELECT t.ticket_id,
       t.title,
       to_char(t.started_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS started,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')  AS closed,
       (SELECT sum(e.hours) FROM worklog.wl_time_entries AS e
         WHERE e.ticket_id = t.ticket_id)                              AS hours
FROM worklog.wl_tickets AS t
WHERE t.ticket_id IN ('DT-0391', 'DT-0398')
ORDER BY t.ticket_id;

\echo '== Check for DF8-08-A. Forecast again on 18 August, using Sprints 9 to 16'
WITH history AS (
    SELECT s.sprint_id, count(*) AS finished
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_tickets AS t
      ON (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
         BETWEEN s.start_date AND s.end_date
    WHERE t.lane = 'project'
      AND t.outcome_status = 'done'
      AND s.sprint_id BETWEEN 9 AND 16
    GROUP BY s.sprint_id
), two AS (
    SELECT a.finished + b.finished AS total
    FROM history AS a CROSS JOIN history AS b
), three AS (
    SELECT two.total + c.finished AS total
    FROM two CROSS JOIN history AS c
), futures AS (
    SELECT 2 AS sprints, total FROM two
    UNION ALL SELECT 3, total FROM three
)
SELECT sprints,
       count(*)                                                    AS combinations,
       count(*) FILTER (WHERE total >= 22)                         AS enough,
       round(100.0 * count(*) FILTER (WHERE total >= 22) / count(*), 1) AS pct_enough
FROM futures
GROUP BY sprints
ORDER BY sprints;

\echo '== Check for DF8-08-A. Cards left on the morning of 18 August'
SELECT count(*) AS cards_left
FROM worklog.wl_tickets
WHERE sprint_id <= 18
  AND closed_at >= TIMESTAMP '2025-08-18 09:00' AT TIME ZONE 'Australia/Sydney';
