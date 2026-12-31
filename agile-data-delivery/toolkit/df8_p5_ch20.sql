-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p5_ch20.sql: Chapter 20, Calculate your project and run capacity split from real work logs
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p5_ch20.sql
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

\echo '== Q2. The split, over 24 sprints and over the whole year'
SELECT v.period,
       sum(e.hours) FILTER (WHERE e.lane = 'project')                                   AS project_hours,
       sum(e.hours) FILTER (WHERE e.lane = 'run')                                       AS run_hours,
       round(100 * sum(e.hours) FILTER (WHERE e.lane = 'project') / sum(e.hours), 1)    AS project_pct,
       round(100 * sum(e.hours) FILTER (WHERE e.lane = 'run') / sum(e.hours), 1)        AS run_pct
FROM (VALUES ('24 sprints', DATE '2025-01-06', DATE '2025-12-07'),
             ('Whole year', DATE '2025-01-01', DATE '2025-12-31')) AS v(period, first_day, last_day)
JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN v.first_day AND v.last_day
GROUP BY v.period
ORDER BY v.period;

\echo '== Q3. Run-lane hours in a sprint: the spread'
WITH per_sprint AS (
    SELECT s.sprint_id,
           sum(e.hours) FILTER (WHERE e.lane = 'run')      AS run_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'project')  AS project_hours,
           sum(e.hours)                                    AS all_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e
      ON e.work_date BETWEEN s.start_date AND s.end_date
    GROUP BY s.sprint_id
)
SELECT min(run_hours)                                                                   AS lowest,
       round(avg(run_hours), 1)                                                         AS average,
       round((percentile_cont(0.5)  WITHIN GROUP (ORDER BY run_hours))::numeric, 1)     AS middle,
       round((percentile_cont(0.75) WITHIN GROUP (ORDER BY run_hours))::numeric, 1)     AS three_in_four,
       max(run_hours)                                                                   AS highest,
       round(avg(all_hours), 1)                                                         AS average_all_hours
FROM per_sprint;

\echo '== Q3, part 2. Every sprint, busiest run lane first'
WITH per_sprint AS (
    SELECT s.sprint_id,
           sum(e.hours) FILTER (WHERE e.lane = 'run')      AS run_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'project')  AS project_hours,
           sum(e.hours)                                    AS all_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e
      ON e.work_date BETWEEN s.start_date AND s.end_date
    GROUP BY s.sprint_id
)
SELECT sprint_id, run_hours, project_hours, all_hours, round(100 * run_hours / all_hours, 1) AS run_pct
FROM per_sprint
ORDER BY run_hours DESC;

\echo '== Q4. Choose a reserve from Sprints 1 to 12, then test it on Sprints 13 to 24'
WITH per_sprint AS (
    SELECT s.sprint_id,
           sum(e.hours) FILTER (WHERE e.lane = 'run')      AS run_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'project')  AS project_hours,
           sum(e.hours)                                    AS all_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e
      ON e.work_date BETWEEN s.start_date AND s.end_date
    GROUP BY s.sprint_id
),
choices AS (
    SELECT 1 AS n, 'The average' AS rule, round(avg(run_hours), 1) AS reserve FROM per_sprint WHERE sprint_id <= 12
    UNION ALL
    SELECT 2, 'Enough for three sprints in four',
           round((percentile_cont(0.75) WITHIN GROUP (ORDER BY run_hours))::numeric, 1)
    FROM per_sprint WHERE sprint_id <= 12
    UNION ALL
    SELECT 3, 'The worst so far', round(max(run_hours), 1) FROM per_sprint WHERE sprint_id <= 12
)
SELECT c.rule, c.reserve,
       count(*) FILTER (WHERE p.run_hours > c.reserve)                    AS sprints_over_of_12,
       round(avg(greatest(c.reserve - p.run_hours, 0)), 1)                AS average_hours_unused
FROM choices AS c CROSS JOIN per_sprint AS p
WHERE p.sprint_id > 12
GROUP BY c.n, c.rule, c.reserve
ORDER BY c.n;

\echo '== Q5. Who carries the run lane, Sprints 1 to 24'
WITH days AS (
    SELECT e.member_id, e.work_date, sum(e.hours) AS hours,
           coalesce(sum(e.hours) FILTER (WHERE e.lane = 'run'), 0) AS run_hours,
           bool_or(e.lane = 'run') AND bool_or(e.lane = 'project') AS both_lanes
    FROM worklog.wl_time_entries AS e
    WHERE e.work_date BETWEEN DATE '2025-01-06' AND DATE '2025-12-07'
    GROUP BY e.member_id, e.work_date
)
SELECT m.role,
       sum(d.run_hours)                                                  AS run_hours,
       round(100 * sum(d.run_hours) / sum(sum(d.run_hours)) OVER (), 1)  AS pct_of_run_lane,
       count(*)                                                          AS days_worked,
       count(*) FILTER (WHERE d.both_lanes)                              AS days_in_both_lanes,
       round(sum(d.hours) / count(*), 1)                                 AS ticket_hours_a_day
FROM days AS d JOIN worklog.wl_team_members AS m USING (member_id)
GROUP BY m.role
ORDER BY run_hours DESC;

\echo '== Q6. How many sprints would a shield have covered? One person is ten days at 5.5 ticket hours'
WITH per_sprint AS (
    SELECT s.sprint_id,
           sum(e.hours) FILTER (WHERE e.lane = 'run')      AS run_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'project')  AS project_hours,
           sum(e.hours)                                    AS all_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e
      ON e.work_date BETWEEN s.start_date AND s.end_date
    GROUP BY s.sprint_id
)
SELECT v.people, v.people * 55 AS shield_hours,
       count(*) FILTER (WHERE p.run_hours <= v.people * 55) AS sprints_covered_of_24
FROM per_sprint AS p CROSS JOIN (VALUES (1), (2), (3)) AS v(people)
GROUP BY v.people
ORDER BY v.people;

\echo '== Q7. After the story: Monday 8 to Sunday 21 December'
SELECT sum(hours) FILTER (WHERE lane = 'run')                             AS run_hours,
       sum(hours) FILTER (WHERE lane = 'project')                         AS project_hours,
       sum(hours)                                                         AS all_hours,
       round(100 * sum(hours) FILTER (WHERE lane = 'run') / sum(hours), 1) AS run_pct
FROM worklog.wl_time_entries
WHERE work_date BETWEEN DATE '2025-12-08' AND DATE '2025-12-21';

\echo '== Check for DF8-20-A. The reserve from the last 12 sprints'
WITH per_sprint AS (
    SELECT s.sprint_id,
           sum(e.hours) FILTER (WHERE e.lane = 'run')      AS run_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'project')  AS project_hours,
           sum(e.hours)                                    AS all_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e
      ON e.work_date BETWEEN s.start_date AND s.end_date
    GROUP BY s.sprint_id
)
SELECT round(avg(run_hours), 1)                                                         AS average,
       round((percentile_cont(0.75) WITHIN GROUP (ORDER BY run_hours))::numeric, 1)     AS three_in_four,
       max(run_hours)                                                                   AS highest,
       (array_agg(sprint_id ORDER BY run_hours DESC))[1]                                AS highest_sprint,
       round(avg(all_hours), 1)                                                         AS average_all_hours
FROM per_sprint
WHERE sprint_id > 12;
