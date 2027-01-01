-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p2_ch09.sql: Chapter 9, Run lean Scrum events that data teams will not dread
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p2_ch09.sql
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

\echo '== Q2. What do the meetings cost in one sprint? The meeting lengths are invented'
WITH team AS (
    SELECT count(*)                       AS people,
           sum(weekly_hours) * 2          AS sprint_hours,
           sum(weekly_hours / 7.5) * 2    AS daily_seats
    FROM worklog.wl_team_members
), calendar (version, daily_minutes, planning_h, review_h, retro_h) AS (
    VALUES ('Old', 35, 4.0, 1.5, 1.5),
           ('New', 15, 2.0, 1.0, 1.0)
)
SELECT c.version,
       round(t.daily_seats * c.daily_minutes / 60, 1)               AS daily_hours,
       round(t.people * (c.planning_h + c.review_h + c.retro_h), 1) AS other_hours,
       round(t.daily_seats * c.daily_minutes / 60
             + t.people * (c.planning_h + c.review_h + c.retro_h), 1) AS total_hours,
       round(100 * (t.daily_seats * c.daily_minutes / 60
             + t.people * (c.planning_h + c.review_h + c.retro_h)) / t.sprint_hours, 1) AS pct_of_sprint
FROM calendar AS c
CROSS JOIN team AS t
ORDER BY c.daily_minutes DESC;

\echo '== Q3. The project lane at 09:15 on Tuesday 26 August'
SELECT t.ticket_id,
       t.title,
       now_in.to_status                                            AS status,
       round(extract(epoch FROM TIMESTAMP '2025-08-26 09:15'
             AT TIME ZONE 'Australia/Sydney' - now_in.changed_at) / 86400, 1) AS days_in_status
FROM worklog.wl_tickets AS t
JOIN LATERAL (
    SELECT e.to_status, e.changed_at
    FROM worklog.wl_status_events AS e
    WHERE e.ticket_id = t.ticket_id
      AND e.changed_at < TIMESTAMP '2025-08-26 09:15' AT TIME ZONE 'Australia/Sydney'
    ORDER BY e.changed_at DESC, e.event_id DESC
    LIMIT 1
) AS now_in ON true
WHERE t.lane = 'project'
  AND t.sprint_id <= 17
  AND now_in.to_status NOT IN ('done', 'cancelled')
ORDER BY array_position(ARRAY['in_review', 'in_progress', 'blocked', 'ready'], now_in.to_status),
         days_in_status DESC, t.ticket_id;

\echo '== Q4. What moved on planned cards since 09:15 on Monday?'
SELECT to_char(e.changed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS moved,
       t.ticket_id,
       t.title,
       e.from_status,
       e.to_status
FROM worklog.wl_status_events AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.lane = 'project'
  AND t.sprint_id <= 17
  AND e.changed_at >= TIMESTAMP '2025-08-25 09:15' AT TIME ZONE 'Australia/Sydney'
  AND e.changed_at <  TIMESTAMP '2025-08-26 09:15' AT TIME ZONE 'Australia/Sydney'
ORDER BY e.changed_at, t.ticket_id;

\echo '== Q5. Planned and finished, Sprints 9 to 16'
SELECT sprint_id                                      AS sprint,
       planned_items                                  AS planned,
       completed_items                                AS finished_in_sprint
FROM worklog.wl_sprints
WHERE sprint_id BETWEEN 9 AND 16
ORDER BY sprint_id;

\echo '== Q5, part 2. The same eight sprints together'
SELECT sum(planned_items)                                            AS planned,
       sum(completed_items)                                          AS finished,
       round(100.0 * sum(completed_items) / sum(planned_items), 1)   AS pct,
       min(completed_items)                                          AS fewest,
       max(completed_items)                                          AS most
FROM worklog.wl_sprints
WHERE sprint_id BETWEEN 9 AND 16;

\echo '== Q6. How long do planned cards stay blocked? Cleared before 18 August'
SELECT count(*)                                                              AS blockers,
       count(*) FILTER (WHERE b.resolved_at - b.opened_at > interval '1 day')  AS over_one_day,
       count(*) FILTER (WHERE b.resolved_at - b.opened_at > interval '3 days') AS over_three_days,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM b.resolved_at - b.opened_at)))::numeric / 86400, 1) AS middle_days
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.lane = 'project'
  AND b.resolved_at < TIMESTAMP '2025-08-18 00:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Q7. The retrospective, 15:00 on Friday 29 August: where did the days go?'
WITH moves AS (
    SELECT e.ticket_id,
           e.to_status,
           e.changed_at AS began,
           lead(e.changed_at) OVER (PARTITION BY e.ticket_id
                                    ORDER BY e.changed_at, e.event_id) AS ended
    FROM worklog.wl_status_events AS e
    JOIN worklog.wl_tickets AS t USING (ticket_id)
    WHERE t.sprint_id = 17
      AND t.started_at IS NOT NULL
), spells AS (
    SELECT to_status,
           extract(epoch FROM least(ended, TIMESTAMP '2025-08-29 15:00' AT TIME ZONE 'Australia/Sydney')
                              - began) / 86400 AS days
    FROM moves
    WHERE began < TIMESTAMP '2025-08-29 15:00' AT TIME ZONE 'Australia/Sydney'
      AND to_status IN ('in_progress', 'blocked', 'in_review')
)
SELECT to_status                                            AS status,
       round(sum(days)::numeric, 1)                         AS card_days,
       round((100 * sum(days) / sum(sum(days)) OVER ())::numeric, 1) AS pct
FROM spells
GROUP BY to_status
ORDER BY card_days DESC;

\echo '== Q8. Every blocker on a Sprint 17 card'
SELECT t.ticket_id,
       b.blocker_type,
       b.owner_team                                                            AS who_can_clear_it,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')    AS opened,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')  AS cleared,
       round(extract(epoch FROM b.resolved_at - b.opened_at) / 86400, 1)         AS days
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id = 17
ORDER BY b.opened_at;

\echo '== Q9. How did Sprint 17 end?'
SELECT s.planned_items                                                         AS planned,
       s.completed_items                                                       AS finished_in_sprint,
       count(*) FILTER (WHERE t.outcome_status = 'cancelled')                  AS cancelled,
       to_char(max(t.closed_at) FILTER (WHERE t.work_type = 'release')
               AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')              AS released,
       (max(t.closed_at) FILTER (WHERE t.work_type = 'release')
               AT TIME ZONE 'Australia/Sydney')::date - s.end_date             AS days_late
FROM worklog.wl_sprints AS s
JOIN worklog.wl_tickets AS t USING (sprint_id)
WHERE s.sprint_id = 17
GROUP BY s.planned_items, s.completed_items, s.end_date;

\echo '== Q9, part 2. The same wait, if approval had been asked for earlier'
SELECT to_char(asked.at_time, 'DD Mon HH24:MI')                                AS asked,
       to_char((asked.at_time AT TIME ZONE 'Australia/Sydney'
                + (b.resolved_at - b.opened_at)) AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS answer_by
FROM worklog.wl_blockers AS b
CROSS JOIN (VALUES (TIMESTAMP '2025-08-18 09:00'), (TIMESTAMP '2025-08-26 09:30')) AS asked (at_time)
WHERE b.ticket_id = 'DT-0424'
ORDER BY asked.at_time;

\echo '== Q10. Days blocked, for cards planned in Sprints 17 to 20'
SELECT t.sprint_id                                                                AS sprint,
       count(*)                                                                   AS blockers,
       round((sum(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400)::numeric, 1) AS card_days_blocked
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id BETWEEN 17 AND 20
GROUP BY t.sprint_id
ORDER BY t.sprint_id;

\echo '== Check for DF8-09-A. The project lane at 09:15 on Friday 22 August'
SELECT t.ticket_id,
       t.title,
       now_in.to_status                                            AS status,
       round(extract(epoch FROM TIMESTAMP '2025-08-22 09:15'
             AT TIME ZONE 'Australia/Sydney' - now_in.changed_at) / 86400, 1) AS days_in_status
FROM worklog.wl_tickets AS t
JOIN LATERAL (
    SELECT e.to_status, e.changed_at
    FROM worklog.wl_status_events AS e
    WHERE e.ticket_id = t.ticket_id
      AND e.changed_at < TIMESTAMP '2025-08-22 09:15' AT TIME ZONE 'Australia/Sydney'
    ORDER BY e.changed_at DESC, e.event_id DESC
    LIMIT 1
) AS now_in ON true
WHERE t.lane = 'project'
  AND t.sprint_id <= 17
  AND now_in.to_status NOT IN ('done', 'cancelled')
ORDER BY array_position(ARRAY['in_review', 'in_progress', 'blocked', 'ready'], now_in.to_status),
         days_in_status DESC, t.ticket_id;

\echo '== Check for DF8-09-A. What moved later that Friday?'
SELECT to_char(e.changed_at AT TIME ZONE 'Australia/Sydney', 'HH24:MI') AS moved,
       t.ticket_id,
       e.from_status,
       e.to_status
FROM worklog.wl_status_events AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id = 17
  AND e.changed_at >= TIMESTAMP '2025-08-22 09:15' AT TIME ZONE 'Australia/Sydney'
  AND e.changed_at <  TIMESTAMP '2025-08-23 00:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY e.changed_at, t.ticket_id;
