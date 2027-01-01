-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p4_ch18.sql: Chapter 18, Turn recurring operational fires into permanent backlog fixes
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p4_ch18.sql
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

\echo '== Q2. Incidents so far, grouped by title and by root-cause tag'
SELECT t.title, i.root_cause_tag, count(*) AS times,
       to_char(max(i.detected_at) AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS last_seen
FROM worklog.wl_incidents AS i
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE i.detected_at < TIMESTAMP '2025-11-24 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY t.title, i.root_cause_tag
ORDER BY times DESC, t.title;

\echo '== Q2, part 2. How many are repeats?'
WITH titles AS (
    SELECT t.title, count(*) AS times
    FROM worklog.wl_incidents AS i JOIN worklog.wl_tickets AS t USING (ticket_id)
    WHERE i.detected_at < TIMESTAMP '2025-11-24 09:00' AT TIME ZONE 'Australia/Sydney'
    GROUP BY t.title
)
SELECT sum(times) AS incidents, count(*) AS different_titles,
       count(*) FILTER (WHERE times > 1) AS titles_seen_again,
       sum(times) FILTER (WHERE times > 1) AS incidents_in_those
FROM titles;

\echo '== Q3. Every kind of repair, with incidents and quiet fixes together'
WITH repairs AS (
    SELECT t.ticket_id, regexp_replace(t.title, ': .*$', '') AS fire
    FROM worklog.wl_tickets AS t
    WHERE t.lane = 'run'
      AND t.work_type IN ('incident', 'data_fix', 'backfill')
      AND t.sbt_event_ref IS NULL
)
SELECT r.fire,
       count(DISTINCT e.ticket_id)                                         AS tickets,
       sum(e.hours)                                                        AS hours_this_year,
       coalesce(sum(e.hours) FILTER (WHERE e.is_toil), 0)                  AS labelled_toil,
       coalesce(sum(e.hours) FILTER (WHERE e.work_date >= DATE '2025-08-25'), 0) AS hours_last_13_weeks
FROM repairs AS r
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE e.work_date < DATE '2025-11-24'
GROUP BY r.fire
ORDER BY hours_this_year DESC;

\echo '== Q4. Toil as a share of run-lane hours'
SELECT sum(hours)                                                          AS run_hours,
       sum(hours) FILTER (WHERE is_toil)                                   AS labelled_toil,
       round(100 * sum(hours) FILTER (WHERE is_toil) / sum(hours), 1)      AS toil_pct
FROM worklog.wl_time_entries
WHERE lane = 'run' AND work_date < DATE '2025-11-24';

\echo '== Q5. The late sales load, by store'
SELECT split_part(t.title, ': ', 2)            AS store,
       count(DISTINCT t.ticket_id)             AS tickets,
       sum(e.hours)                            AS hours
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.title LIKE 'Rerun late sales load%'
  AND e.work_date < DATE '2025-11-24'
GROUP BY 1
ORDER BY tickets DESC, store;

\echo '== Q6. What do SBT cards usually take?'
SELECT t.work_type, count(DISTINCT t.ticket_id) AS cards,
       round(sum(e.hours) / count(DISTINCT t.ticket_id), 1) AS average_hours
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.lane = 'project' AND t.work_type IN ('discovery', 'build')
  AND t.closed_at < TIMESTAMP '2025-11-24 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY t.work_type
ORDER BY t.work_type DESC;

\echo '== Q7. When would a fix pay for itself?'
WITH cost AS (
    SELECT sum(e.hours) / 13.0 AS hours_a_week
    FROM worklog.wl_tickets AS t JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.title LIKE 'Rerun late sales load%'
      AND e.work_date >= DATE '2025-08-25' AND e.work_date < DATE '2025-11-24'
)
SELECT round(hours_a_week, 1)                      AS hours_a_week,
       v.share_removed_pct,
       ceil(70 / (hours_a_week * v.share_removed_pct / 100)) AS weeks_to_pay_back_70_hours
FROM cost CROSS JOIN (VALUES (100), (75), (50)) AS v(share_removed_pct)
ORDER BY v.share_removed_pct DESC;

\echo '== Q8. After the story: the same fires from 24 November to 31 December'
SELECT regexp_replace(t.title, ': .*$', '') AS fire,
       count(*) AS new_tickets,
       string_agg(t.ticket_id, ', ' ORDER BY t.created_at) AS which
FROM worklog.wl_tickets AS t
WHERE t.lane = 'run'
  AND t.work_type IN ('incident', 'data_fix', 'backfill')
  AND t.created_at >= TIMESTAMP '2025-11-24 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY 1
ORDER BY new_tickets DESC, fire;

\echo '== Check for DF8-18-A. The duplicate supplier rows, 13 weeks at a time'
SELECT v.label AS weeks,
       count(DISTINCT e.ticket_id) AS tickets,
       coalesce(sum(e.hours), 0) AS hours,
       round(coalesce(sum(e.hours), 0) / 13.0, 1) AS hours_a_week
FROM (VALUES ('24 Feb to 25 May', DATE '2025-02-24'), ('26 May to 24 Aug', DATE '2025-05-26'),
             ('25 Aug to 23 Nov', DATE '2025-08-25')) AS v(label, first_day)
LEFT JOIN (worklog.wl_time_entries AS e
           JOIN worklog.wl_tickets AS t ON t.ticket_id = e.ticket_id
                                       AND t.title = 'Fix duplicate supplier rows')
       ON e.work_date >= v.first_day AND e.work_date < v.first_day + 91
GROUP BY v.label, v.first_day
ORDER BY v.first_day;
