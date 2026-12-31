-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p1_ch04.sql: Chapter 4, Separate the project lane from the run lane
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p1_ch04.sql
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

\echo '== Q2. How did Sprint 19 end?'
SELECT s.sprint_id        AS sprint,
       s.start_date,
       s.end_date,
       s.planned_items    AS planned,
       s.completed_items  AS completed,
       t.title            AS release,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date AS released_on
FROM worklog.wl_sprints AS s
JOIN worklog.wl_tickets AS t USING (sprint_id)
WHERE s.sprint_id = 19
  AND t.work_type = 'release';

\echo '== Q3. The Finance extracts worked on during Sprint 19'
SELECT t.ticket_id,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS asked,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')  AS closed,
       m.role                                AS ticket_owner,
       sum(e.hours)                          AS hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
JOIN worklog.wl_team_members AS m ON m.member_id = t.owner_id
WHERE e.work_date BETWEEN DATE '2025-09-15' AND DATE '2025-09-28'
  AND t.title LIKE 'Finance extract:%'
GROUP BY t.ticket_id, m.role
ORDER BY t.ticket_id;

\echo '== Q4. Where did the Sprint 19 hours go?'
SELECT CASE WHEN t.lane = 'project' AND t.sprint_id = 19 THEN '1 Sprint 19 cards'
            WHEN t.lane = 'project' THEN '2 Cards carried over from Sprint 18'
            WHEN t.title LIKE 'Finance extract:%' THEN '3 Finance extracts'
            ELSE '4 All other run-lane work' END                AS work,
       sum(e.hours)                                             AS hours,
       round(100 * sum(e.hours) / sum(sum(e.hours)) OVER (), 1) AS pct
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.work_date BETWEEN DATE '2025-09-15' AND DATE '2025-09-28'
GROUP BY 1
ORDER BY 1;

\echo '== Q5. Which Sprint 19 cards missed the end, and what had stopped them?'
SELECT t.ticket_id,
       t.title,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS closed,
       b.blocker_type,
       b.owner_team  AS who_can_clear_it,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')   AS opened,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS cleared
FROM worklog.wl_tickets AS t
JOIN worklog.wl_sprints AS s USING (sprint_id)
LEFT JOIN worklog.wl_blockers AS b USING (ticket_id)
WHERE t.sprint_id = 19
  AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date > s.end_date
ORDER BY t.ticket_id;

\echo '== Q6. Who worked in both lanes during Sprint 19?'
SELECT m.role,
       m.lane_default,
       sum(e.hours) FILTER (WHERE e.lane = 'project')            AS project_hours,
       COALESCE(sum(e.hours) FILTER (WHERE e.lane = 'run'), 0)   AS run_hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_team_members AS m USING (member_id)
WHERE e.work_date BETWEEN DATE '2025-09-15' AND DATE '2025-09-28'
GROUP BY m.member_id
ORDER BY m.member_id;

\echo '== Q7. How often did one person work in both lanes on the same day?'
SELECT count(*)                          AS person_days,
       count(*) FILTER (WHERE lanes = 2) AS days_in_both_lanes
FROM (
    SELECT member_id, work_date, count(DISTINCT lane) AS lanes
    FROM worklog.wl_time_entries
    WHERE work_date BETWEEN DATE '2025-09-15' AND DATE '2025-09-28'
    GROUP BY member_id, work_date
) AS day;

\echo '== Q8. How much does the run lane take from sprint to sprint?'
SELECT sprint, run_hours, run_pct
FROM (
    SELECT s.sprint_id AS sprint,
           sum(e.hours) FILTER (WHERE e.lane = 'run') AS run_hours,
           round(100 * sum(e.hours) FILTER (WHERE e.lane = 'run')
                     / sum(e.hours), 1)               AS run_pct
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e
      ON e.work_date BETWEEN s.start_date AND s.end_date
    GROUP BY s.sprint_id
) AS split
ORDER BY run_pct, sprint;

\echo '== Check for DF8-04-A. Run-lane hours by when the ticket arrived'
SELECT s.sprint_id AS sprint,
       sum(e.hours) AS run_hours,
       sum(e.hours) FILTER (
           WHERE (t.created_at AT TIME ZONE 'Australia/Sydney')::date >= s.start_date)
                    AS arrived_in_sprint,
       COALESCE(sum(e.hours) FILTER (
           WHERE (t.created_at AT TIME ZONE 'Australia/Sydney')::date < s.start_date), 0)
                    AS already_waiting
FROM worklog.wl_sprints AS s
JOIN worklog.wl_time_entries AS e
  ON e.work_date BETWEEN s.start_date AND s.end_date
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.lane = 'run'
  AND s.sprint_id BETWEEN 1 AND 6
GROUP BY ROLLUP (s.sprint_id)
ORDER BY s.sprint_id;

\echo '== Check for DF8-04-A. The share that arrived during the sprint'
SELECT round(100 * sum(e.hours) FILTER (
           WHERE (t.created_at AT TIME ZONE 'Australia/Sydney')::date >= s.start_date)
           / sum(e.hours), 1) AS pct_arrived_in_sprint
FROM worklog.wl_sprints AS s
JOIN worklog.wl_time_entries AS e
  ON e.work_date BETWEEN s.start_date AND s.end_date
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.lane = 'run'
  AND s.sprint_id BETWEEN 1 AND 6;

\echo '== Check for DF8-04-B. Lane, type and class for the ten tickets'
SELECT ticket_id, title, lane, work_type, class_of_service
FROM worklog.wl_tickets
WHERE ticket_id IN ('DT-0459', 'DT-0469', 'DT-0477', 'DT-0478', 'DT-0483',
                    'DT-0486', 'DT-0489', 'DT-0492', 'DT-0498', 'DT-0500')
ORDER BY ticket_id;

\echo '== Check for DF8-04-B. How often do supplier rows need fixing?'
SELECT count(*) AS tickets, sum(hours) AS hours
FROM (
    SELECT t.ticket_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    LEFT JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.title = 'Fix duplicate supplier rows'
    GROUP BY t.ticket_id
) AS fix;
