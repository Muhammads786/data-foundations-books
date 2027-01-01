-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p4_ch17.sql: Chapter 17, Handle a live data incident from detection to post-incident review
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p4_ch17.sql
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

\echo '== Q2. The timeline, Sydney time. Rows marked Volume 2 come from that book, not from the work log'
WITH moments AS (
    SELECT TIMESTAMP '2025-10-31 14:00' AT TIME ZONE 'Australia/Sydney' AS at_time, 'Volume 2' AS source, 'The simulated freezer starts to fail' AS what
    UNION ALL
    SELECT TIMESTAMP '2025-10-31 15:30' AT TIME ZONE 'Australia/Sydney', 'Volume 2', 'First of four warm readings in a row'
    UNION ALL
    SELECT detected_at, 'Work log', 'Incident raised: ' || severity
    FROM worklog.wl_incidents WHERE sbt_event_ref = 'freezer_failure'
    UNION ALL
    SELECT t.started_at, 'Work log', 'Work starts on ' || t.ticket_id
    FROM worklog.wl_tickets AS t JOIN worklog.wl_incidents AS i USING (ticket_id)
    WHERE i.sbt_event_ref = 'freezer_failure'
    UNION ALL
    SELECT users_notified_at, 'Work log', 'Users told'
    FROM worklog.wl_incidents WHERE sbt_event_ref = 'freezer_failure'
    UNION ALL
    SELECT resolved_at, 'Work log', 'Readings rebuilt, incident closed'
    FROM worklog.wl_incidents WHERE sbt_event_ref = 'freezer_failure'
    UNION ALL
    SELECT created_at, 'Work log', 'Insurer asks for figures: ' || ticket_id
    FROM worklog.wl_tickets WHERE title = 'Stock write-off numbers for the insurer'
    UNION ALL
    SELECT closed_at, 'Work log', 'Insurer figures finished'
    FROM worklog.wl_tickets WHERE title = 'Stock write-off numbers for the insurer'
)
SELECT to_char(at_time AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon HH24:MI') AS sydney_time, source, what
FROM moments
ORDER BY at_time;

\echo '== Q3. The gaps that matter'
SELECT severity,
       round(extract(epoch FROM t.started_at - i.detected_at) / 60)          AS minutes_to_start,
       round(extract(epoch FROM i.users_notified_at - i.detected_at) / 60)   AS minutes_to_tell,
       round(extract(epoch FROM i.resolved_at - i.detected_at) / 3600, 1)    AS hours_to_resolve
FROM worklog.wl_incidents AS i
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE i.sbt_event_ref = 'freezer_failure';

\echo '== Q4. How long did users wait to be told, before 31 October?'
SELECT coalesce(i.severity, 'All')                                           AS severity,
       count(*)                                                              AS incidents,
       count(i.users_notified_at)                                            AS users_told,
       count(*) - count(i.users_notified_at)                                 AS nothing_recorded,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM i.users_notified_at - i.detected_at)))::numeric / 60) AS middle_minutes,
       count(*) FILTER (WHERE i.users_notified_at - i.detected_at <= INTERVAL '1 hour')      AS told_in_an_hour
FROM worklog.wl_incidents AS i
WHERE i.detected_at < TIMESTAMP '2025-10-31 16:15' AT TIME ZONE 'Australia/Sydney'
GROUP BY ROLLUP (i.severity)
ORDER BY i.severity NULLS LAST;

\echo '== Q5. Who worked on the event, and when'
SELECT to_char(e.work_date, 'Dy DD Mon')       AS day,
       e.ticket_id,
       m.role,
       e.hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_team_members AS m USING (member_id)
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sbt_event_ref = 'freezer_failure'
  AND t.class_of_service = 'expedite'
ORDER BY e.work_date, e.ticket_id, e.hours DESC;

\echo '== Q5, part 2. Total hours by ticket'
SELECT e.ticket_id, sum(e.hours) AS hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sbt_event_ref = 'freezer_failure' AND t.class_of_service = 'expedite'
GROUP BY e.ticket_id ORDER BY e.ticket_id;

\echo '== Q6. After the review: the incidents of November and December'
SELECT i.incident_id, i.severity,
       to_char(i.detected_at AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon HH24:MI') AS raised,
       round(extract(epoch FROM i.users_notified_at - i.detected_at) / 60) AS minutes_to_tell
FROM worklog.wl_incidents AS i
WHERE i.detected_at > TIMESTAMP '2025-11-01 00:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY i.detected_at;

\echo '== Q6, part 2. The same incidents, counted'
SELECT count(*)                                AS incidents,
       count(i.users_notified_at)              AS users_told,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM i.users_notified_at - i.detected_at)))::numeric / 60) AS middle_minutes,
       count(*) FILTER (WHERE i.users_notified_at - i.detected_at <= INTERVAL '1 hour')      AS told_in_an_hour
FROM worklog.wl_incidents AS i
WHERE i.detected_at > TIMESTAMP '2025-11-01 00:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Check for DF8-17-A. Sev-2 incidents before 31 October, slowest first'
SELECT t.ticket_id, t.title,
       to_char(i.detected_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')        AS raised,
       to_char(i.users_notified_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')  AS told,
       round(extract(epoch FROM i.users_notified_at - i.detected_at) / 60)     AS minutes_to_tell,
       round(extract(epoch FROM i.resolved_at - i.detected_at) / 60)           AS minutes_to_resolve
FROM worklog.wl_incidents AS i
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE i.severity = 'Sev-2'
  AND i.detected_at < TIMESTAMP '2025-10-31 16:15' AT TIME ZONE 'Australia/Sydney'
ORDER BY minutes_to_tell DESC NULLS FIRST, i.detected_at;
