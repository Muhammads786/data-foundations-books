-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p1_ch03.sql: Chapter 3, Translate software Agile into data reality
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p1_ch03.sql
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

\echo '== Q2. How did Sprint 7 end?'
SELECT s.sprint_id        AS sprint,
       s.start_date,
       s.end_date,
       s.planned_items    AS planned,
       s.completed_items  AS completed,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date AS released_on,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
           - s.end_date   AS days_late
FROM worklog.wl_sprints AS s
JOIN worklog.wl_tickets AS t USING (sprint_id)
WHERE s.sprint_id = 7
  AND t.work_type = 'release';

\echo '== Q3. What stopped work on the Sprint 7 cards?'
SELECT t.ticket_id,
       t.title,
       b.blocker_type,
       b.owner_team  AS who_can_clear_it,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI') AS opened,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI') AS cleared,
       round(extract(epoch FROM b.resolved_at - b.opened_at) / 3600, 1)
                     AS elapsed_hours
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id = 7
ORDER BY b.opened_at;

\echo '== Q4. The run-lane work the rename created'
SELECT t.ticket_id,
       t.title,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS created,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')  AS closed,
       sum(e.hours) AS hours
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.sbt_event_ref = 'web_field_rename'
  AND t.lane = 'run'
GROUP BY t.ticket_id
ORDER BY t.created_at;

\echo '== Q5. The two weeks of Sprint 7'
SELECT date_trunc('week', e.work_date)::date           AS week_starting,
       sum(e.hours) FILTER (WHERE e.lane = 'project')  AS project_hours,
       sum(e.hours) FILTER (WHERE e.lane = 'run')      AS run_hours,
       sum(e.hours) FILTER (WHERE e.lane = 'run'
           AND t.sbt_event_ref = 'web_field_rename')   AS rename_run_hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.work_date BETWEEN DATE '2025-03-31' AND DATE '2025-04-13'
GROUP BY 1
ORDER BY 1;

\echo '== Q6. Which Sprint 7 cards finished after the sprint?'
SELECT t.ticket_id,
       t.title,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS closed,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date - s.end_date AS days_after_sprint
FROM worklog.wl_tickets AS t
JOIN worklog.wl_sprints AS s USING (sprint_id)
WHERE t.sprint_id = 7
  AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date > s.end_date
ORDER BY t.closed_at;

\echo '== Q7. How long did users wait to hear?'
SELECT i.sbt_event_ref,
       to_char(i.detected_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')       AS detected,
       to_char(i.users_notified_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS users_told,
       (extract(epoch FROM i.users_notified_at - i.detected_at) / 60)::int AS minutes_to_tell
FROM worklog.wl_incidents AS i
WHERE i.sbt_event_ref IN ('checkout_release', 'web_field_rename')
ORDER BY i.detected_at;

\echo '== Q8. How much does effort vary inside one kind of planned card?'
SELECT work_type,
       count(*)             AS cards,
       min(hours)           AS smallest,
       round(avg(hours), 1) AS average,
       max(hours)           AS largest
FROM (
    SELECT t.ticket_id, t.work_type, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'project'
    GROUP BY t.ticket_id
) AS card
GROUP BY work_type
ORDER BY work_type;

\echo '== Check for DF8-03-A. Blocked time caused by the rename'
SELECT count(*)                                         AS blockers,
       round(sum(extract(epoch FROM b.resolved_at - b.opened_at)) / 3600, 1)
                                                        AS added_up_hours,
       round(extract(epoch FROM max(b.resolved_at) - min(b.opened_at)) / 3600, 1)
                                                        AS first_to_last_hours
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sbt_event_ref = 'web_field_rename';

\echo '== Check for DF8-03-A. The clock change inside the longest blocker'
SELECT round(extract(epoch FROM resolved_at - opened_at) / 3600, 1) AS real_hours,
       round(extract(epoch FROM (resolved_at AT TIME ZONE 'Australia/Sydney')
                              - (opened_at AT TIME ZONE 'Australia/Sydney')) / 3600, 1) AS wall_clock_hours
FROM worklog.wl_blockers
WHERE ticket_id = 'DT-0163';
