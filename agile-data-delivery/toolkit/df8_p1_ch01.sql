-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p1_ch01.sql: Chapter 1, Your first Monday
-- Chapter file version: v0.2. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p1_ch01.sql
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

\echo '== Q2. The comforting answer: are the January to March releases done?'
SELECT count(*)                                         AS planned_releases,
       count(*) FILTER (WHERE outcome_status = 'done')  AS done
FROM worklog.wl_tickets
WHERE work_type = 'release'
  AND sprint_id BETWEEN 1 AND 6;

\echo '== Q3. The useful answer: were they done by the end of their sprint?'
SELECT t.sprint_id                                 AS sprint,
       t.ticket_id,
       t.title,
       s.end_date                                  AS promised_by,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
                                                   AS released_on,
       GREATEST((t.closed_at AT TIME ZONE 'Australia/Sydney')::date
                - s.end_date, 0)                   AS days_late
FROM worklog.wl_tickets AS t
JOIN worklog.wl_sprints AS s USING (sprint_id)
WHERE t.work_type = 'release'
  AND t.sprint_id BETWEEN 1 AND 6
ORDER BY t.sprint_id;

\echo '== Q4. What was each missed release waiting for?'
SELECT t.sprint_id                                AS sprint,
       b.blocker_type,
       b.owner_team                               AS who_can_clear_it,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI') AS opened,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI') AS cleared
FROM worklog.wl_tickets AS t
JOIN worklog.wl_sprints AS s USING (sprint_id)
LEFT JOIN worklog.wl_blockers AS b USING (ticket_id)
WHERE t.work_type = 'release'
  AND t.sprint_id BETWEEN 1 AND 6
  AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date > s.end_date
ORDER BY t.sprint_id, b.opened_at;

\echo '== Q5. The checkout Monday: every card tagged to the event'
SELECT t.ticket_id,
       t.title,
       t.lane,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI') AS created,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI') AS closed,
       sum(e.hours)                            AS hours
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.sbt_event_ref = 'checkout_release'
GROUP BY t.ticket_id
ORDER BY t.created_at;

\echo '== Q6. Planned and unplanned hours in the first six sprints'
-- Project-lane hours are planned sprint work, including work carried over.
-- Run-lane hours are daily operations. Some of those are routine, so lane is a
-- first cut at planned versus unplanned, not a perfect one.
SELECT s.sprint_id                                               AS sprint,
       sum(e.hours) FILTER (WHERE e.lane = 'project')            AS project_hours,
       sum(e.hours) FILTER (WHERE e.lane = 'run')                AS run_hours,
       round(100 * sum(e.hours) FILTER (WHERE e.lane = 'run')
                 / sum(e.hours), 1)                              AS run_pct,
       s.planned_items                                           AS planned,
       s.completed_items                                         AS completed
FROM worklog.wl_sprints AS s
JOIN worklog.wl_time_entries AS e
  ON e.work_date BETWEEN s.start_date AND s.end_date
WHERE s.sprint_id BETWEEN 1 AND 6
GROUP BY s.sprint_id
ORDER BY s.sprint_id;

\echo '== Q7. The two weeks of Sprint 3'
SELECT date_trunc('week', e.work_date)::date                     AS week_starting,
       sum(e.hours) FILTER (WHERE e.lane = 'project')            AS project_hours,
       sum(e.hours) FILTER (WHERE e.lane = 'run')                AS run_hours,
       COALESCE(sum(e.hours) FILTER (WHERE e.lane = 'run'
           AND t.sbt_event_ref = 'checkout_release'), 0)         AS checkout_run_hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.work_date BETWEEN DATE '2025-02-03' AND DATE '2025-02-16'
GROUP BY 1
ORDER BY 1;

\echo '== Q8. Blockers opened January to March, by type'
SELECT blocker_type,
       count(*)                                          AS blockers,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
FROM worklog.wl_blockers
WHERE opened_at >= TIMESTAMP '2025-01-01' AT TIME ZONE 'Australia/Sydney'
  AND opened_at <  TIMESTAMP '2025-04-01' AT TIME ZONE 'Australia/Sydney'
GROUP BY blocker_type
ORDER BY blockers DESC, blocker_type;

\echo '== Q9. How long did users wait to hear about the checkout incident?'
SELECT i.severity,
       to_char(i.detected_at AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI') AS detected,
       to_char(i.users_notified_at AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI') AS users_told,
       (extract(epoch FROM i.users_notified_at - i.detected_at) / 60)::int AS minutes_to_tell
FROM worklog.wl_incidents AS i
WHERE i.sbt_event_ref = 'checkout_release';

\echo '== Check for DF8-01-A. Upstream-change blockers by the team that can clear them'
SELECT owner_team,
       count(*)                  AS blockers,
       count(DISTINCT ticket_id) AS tickets_stopped
FROM worklog.wl_blockers
WHERE blocker_type = 'upstream_change'
  AND opened_at >= TIMESTAMP '2025-01-01' AT TIME ZONE 'Australia/Sydney'
  AND opened_at <  TIMESTAMP '2025-04-01' AT TIME ZONE 'Australia/Sydney'
GROUP BY owner_team
ORDER BY blockers DESC, owner_team;

\echo '== Check for DF8-01-B. Lane, type and class for the six requests'
SELECT ticket_id, title, lane, work_type, class_of_service
FROM worklog.wl_tickets
WHERE ticket_id IN ('DT-0094', 'DT-0101', 'DT-0104', 'DT-0119', 'DT-0121', 'DT-0139')
ORDER BY ticket_id;
