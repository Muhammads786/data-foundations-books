-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p3_ch12.sql: Chapter 12, Place governance, security, and quality gates inside the sprint
-- Chapter file version: v0.2. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p3_ch12.sql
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

\echo '== Q2. What was finished when the release asked for approval, 09:30 on 3 November?'
SELECT t.ticket_id,
       split_part(t.title, ' for ', 1)                                         AS card,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')    AS closed,
       t.closed_at < TIMESTAMP '2025-11-03 09:30' AT TIME ZONE 'Australia/Sydney' AS ready
FROM worklog.wl_tickets AS t
WHERE t.sprint_id = 22
  AND t.work_type <> 'release'
ORDER BY t.closed_at;

\echo '== Q3. How long do approvals take? Planned cards, cleared before 3 November'
SELECT coalesce(b.owner_team, 'All')                                     AS who_approves,
       count(*)                                                          AS approvals,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM b.resolved_at - b.opened_at)))::numeric / 86400, 1) AS middle_days,
       round(max(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400, 1)              AS longest_days
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE b.blocker_type = 'approval_wait'
  AND t.lane = 'project'
  AND b.resolved_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY ROLLUP (b.owner_team)
ORDER BY b.owner_team NULLS LAST;

\echo '== Q4. When in the sprint was approval asked for? The same waits'
SELECT CASE WHEN (b.opened_at AT TIME ZONE 'Australia/Sydney')::date - s.start_date < 7 THEN '1 First week'
            WHEN (b.opened_at AT TIME ZONE 'Australia/Sydney')::date <= s.end_date      THEN '2 Second week'
            ELSE '3 After the sprint' END                                AS asked_in,
       count(*)                                                          AS approvals
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
JOIN worklog.wl_sprints AS s USING (sprint_id)
WHERE b.blocker_type = 'approval_wait'
  AND b.resolved_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY 1
ORDER BY 1;

\echo '== Q4, part 2. How long did the approvals take that were asked for in the first week?'
SELECT coalesce(b.owner_team, 'All')                                     AS who_approves,
       count(*)                                                          AS approvals,
       round(min(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400, 1)              AS shortest_days,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM b.resolved_at - b.opened_at)))::numeric / 86400, 1) AS middle_days,
       round(max(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400, 1)              AS longest_days
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
JOIN worklog.wl_sprints AS s USING (sprint_id)
WHERE b.blocker_type = 'approval_wait'
  AND b.resolved_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
  AND (b.opened_at AT TIME ZONE 'Australia/Sydney')::date - s.start_date < 7
GROUP BY ROLLUP (b.owner_team)
ORDER BY b.owner_team NULLS LAST;

\echo '== Q5. How much work are the governance cards? Finished before 3 November'
SELECT count(DISTINCT t.ticket_id)                                       AS cards,
       round(sum(e.hours) / count(DISTINCT t.ticket_id), 1)              AS average_hours,
       round(100 * sum(e.hours) / (
           SELECT sum(p.hours)
           FROM worklog.wl_time_entries AS p
           WHERE p.lane = 'project'
             AND p.work_date < DATE '2025-11-03'), 1)                    AS pct_of_project_hours
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.work_type = 'governance'
  AND t.outcome_status = 'done'
  AND t.closed_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Q6. A gate that answers GO or STOP. The six results are invented'
WITH gate (line, checked_by, result, exception_allowed, exception_signed) AS (
    VALUES ('Totals match the source',        'BI Analyst',    'pass',    true,  false),
           ('Personal fields are masked',     'Data Steward',  'not run', false, false),
           ('Access list matches the roles',  'Data Steward',  'pass',    false, false),
           ('Meaning and retention agreed',   'Data owner',    'pass',    true,  false),
           ('Rollback was tried',             'Data Engineer', 'fail',    true,  true),
           ('Users have been told',           'Delivery Lead', 'pass',    true,  false)
), judged AS (
    SELECT line,
           result = 'pass' OR (exception_allowed AND exception_signed) AS clear
    FROM gate
)
SELECT CASE WHEN bool_and(clear) THEN 'GO' ELSE 'STOP' END        AS decision,
       count(*) FILTER (WHERE NOT clear)                         AS lines_in_the_way,
       string_agg(line, ', ') FILTER (WHERE NOT clear)           AS which
FROM judged;

\echo '== Q7. What if the rules had gone to Finance at 09:00 the week before, or on the first morning?'
SELECT round(extract(epoch FROM b.resolved_at - b.opened_at) / 86400, 1)         AS days_waited,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')  AS really_cleared,
       to_char((TIMESTAMP '2025-10-20 09:00' AT TIME ZONE 'Australia/Sydney'
                + (b.resolved_at - b.opened_at)) AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI')                                                AS if_asked_20_oct,
       to_char((TIMESTAMP '2025-10-27 09:00' AT TIME ZONE 'Australia/Sydney'
                + (b.resolved_at - b.opened_at)) AT TIME ZONE 'Australia/Sydney',
               'DD Mon HH24:MI')                                                AS if_asked_27_oct
FROM worklog.wl_blockers AS b
WHERE b.ticket_id = 'DT-0535';

\echo '== Q8. How did Sprint 22 end?'
SELECT s.planned_items                                                         AS planned,
       s.completed_items                                                       AS finished_in_sprint,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')    AS released,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date - s.end_date        AS days_late,
       (SELECT to_char(d.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')
        FROM worklog.wl_tickets AS d
        WHERE d.sprint_id = 22
          AND d.title LIKE 'Design storage%')                                  AS storage_design_closed
FROM worklog.wl_sprints AS s
JOIN worklog.wl_tickets AS t USING (sprint_id)
WHERE s.sprint_id = 22
  AND t.work_type = 'release';

\echo '== Check for DF8-12-A. Every approval wait on a planned card in 2025'
SELECT CASE WHEN (b.opened_at AT TIME ZONE 'Australia/Sydney')::date - s.start_date < 7 THEN '1 First week'
            WHEN (b.opened_at AT TIME ZONE 'Australia/Sydney')::date <= s.end_date      THEN '2 Second week'
            ELSE '3 After the sprint' END                                AS asked_in,
       count(*)                                                          AS approvals,
       count(*) FILTER (
           WHERE (t.closed_at AT TIME ZONE 'Australia/Sydney')::date > s.end_date) AS card_finished_late,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM b.resolved_at - b.opened_at)))::numeric / 86400, 1) AS middle_days
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
JOIN worklog.wl_sprints AS s USING (sprint_id)
WHERE b.blocker_type = 'approval_wait'
GROUP BY 1
ORDER BY 1;
