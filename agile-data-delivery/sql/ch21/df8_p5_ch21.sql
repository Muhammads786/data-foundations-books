-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p5_ch21.sql: Chapter 21, Hold the capacity line when an executive says no to every trade-off
-- Chapter file version: v0.2. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p5_ch21.sql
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

\echo '== Q2. What did one sprint goal cost in hours? Sprints 1 to 24, work done before 10 December'
WITH goal AS (
    SELECT t.sprint_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'project'
      AND e.work_date < DATE '2025-12-10'
    GROUP BY t.sprint_id
)
SELECT count(*) AS goals,
       min(hours) AS smallest,
       round(avg(hours), 1) AS average,
       max(hours) AS largest
FROM goal;

\echo '== Q3. Eight goals into six sprints: does the list fit? 193 planned hours a sprint, from Chapter 20'
-- The late sales card from Chapter 18 was promised first. It needs about 70 hours.
WITH goal AS (
    SELECT t.sprint_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'project'
      AND e.work_date < DATE '2025-12-10'
    GROUP BY t.sprint_id
)
SELECT v.goals_wanted,
       round(v.goals_wanted * avg(g.hours)) AS goal_hours,
       round(v.goals_wanted * avg(g.hours)) + 70 AS with_late_sales_card,
       6 * 193 AS hours_free,
       6 * 193 - round(v.goals_wanted * avg(g.hours)) AS left_before_card,
       6 * 193 - round(v.goals_wanted * avg(g.hours)) - 70 AS left_after_card
FROM goal AS g CROSS JOIN (VALUES (5), (6), (8)) AS v(goals_wanted)
GROUP BY v.goals_wanted
ORDER BY v.goals_wanted;

\echo '== Q4. What does a smaller reserve really buy? Tested on Sprints 1 to 24'
WITH per_sprint AS (
    SELECT s.sprint_id, sum(e.hours) AS run_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e
      ON e.work_date BETWEEN s.start_date AND s.end_date
    WHERE e.lane = 'run'
    GROUP BY s.sprint_id
)
SELECT r.reserve,
       count(*) FILTER (WHERE p.run_hours > r.reserve) AS sprints_over,
       110 - r.reserve AS freed_on_paper,
       round(avg(greatest(p.run_hours - r.reserve, 0)), 1) AS average_overflow,
       round(110 - r.reserve
             - avg(greatest(p.run_hours - r.reserve, 0))
             + avg(greatest(p.run_hours - 110, 0)), 1) AS freed_in_practice
FROM per_sprint AS p CROSS JOIN (VALUES (110), (100), (80)) AS r(reserve)
GROUP BY r.reserve
ORDER BY r.reserve DESC;

\echo '== Q5. Which reports are made by hand? Asked for before 10 December'
SELECT CASE WHEN t.title LIKE 'Finance extract:%' THEN 'Finance extract, sales by store'
            WHEN t.title LIKE 'Explain a stock variance:%' THEN 'Explain a stock variance'
            ELSE t.title END AS report,
       count(DISTINCT t.ticket_id) AS times_asked,
       sum(e.hours) AS hours,
       round(sum(e.hours) / 24 * 6, 1) AS hours_in_six_sprints
FROM worklog.wl_tickets AS t
LEFT JOIN worklog.wl_time_entries AS e
  ON e.ticket_id = t.ticket_id AND e.work_date < DATE '2025-12-10'
WHERE t.work_type = 'adhoc_request'
  AND t.created_at < TIMESTAMP '2025-12-10 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY 1
ORDER BY hours DESC;

\echo '== Q5, part 2. Both changes together: three reports stop, and the reserve falls from 110 to 80'
-- Query from lead review 4. A reserve is hours left empty, so each sprint loses the larger of the reserve and the real hours.
WITH x AS (
  SELECT s.sprint_id,
         sum(e.hours) FILTER (WHERE e.lane = 'run') AS run,
         coalesce(sum(e.hours) FILTER (WHERE e.lane = 'run'
           AND (t.title LIKE 'Finance extract%' OR t.title LIKE '%romotion numbers%' OR t.title LIKE 'Loyalty list%')), 0) AS reports
  FROM worklog.wl_sprints AS s
  JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
  JOIN worklog.wl_tickets AS t USING (ticket_id)
  GROUP BY s.sprint_id
)
SELECT round(6 * avg(greatest(110, run) - greatest(80, run - reports)), 1)     AS freed_all_reports,
       round(6 * avg(greatest(110, run) - greatest(80, run - reports / 2)), 1) AS freed_half_reports
FROM x;

\echo '== Q5, part 3. How often would daily work still pass a reserve of 80?'
WITH x AS (
  SELECT s.sprint_id,
         sum(e.hours) FILTER (WHERE e.lane = 'run') AS run,
         coalesce(sum(e.hours) FILTER (WHERE e.lane = 'run'
           AND (t.title LIKE 'Finance extract%' OR t.title LIKE '%romotion numbers%' OR t.title LIKE 'Loyalty list%')), 0) AS reports
  FROM worklog.wl_sprints AS s
  JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
  JOIN worklog.wl_tickets AS t USING (ticket_id)
  GROUP BY s.sprint_id
)
SELECT count(*) FILTER (WHERE run > 80)               AS nothing_stops,
       count(*) FILTER (WHERE run - reports / 2 > 80) AS half_the_report_hours_go,
       count(*) FILTER (WHERE run - reports > 80)     AS all_the_report_hours_go
FROM x;

\echo '== Q5, part 4. The room for a sixth goal: 29 hours left over, plus what both changes free'
WITH goal AS (
    SELECT t.sprint_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'project'
      AND e.work_date < DATE '2025-12-10'
    GROUP BY t.sprint_id
), room AS (
    SELECT 6 * 193 - round(5 * avg(hours)) - 70 AS left_over, round(avg(hours), 1) AS one_goal
    FROM goal
), x AS (
  SELECT s.sprint_id,
         sum(e.hours) FILTER (WHERE e.lane = 'run') AS run,
         coalesce(sum(e.hours) FILTER (WHERE e.lane = 'run'
           AND (t.title LIKE 'Finance extract%' OR t.title LIKE '%romotion numbers%' OR t.title LIKE 'Loyalty list%')), 0) AS reports
  FROM worklog.wl_sprints AS s
  JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
  JOIN worklog.wl_tickets AS t USING (ticket_id)
  GROUP BY s.sprint_id
)
SELECT r.left_over,
       r.left_over + round(6 * avg(greatest(110, run) - greatest(80, run - reports)), 1)     AS room_all_reports,
       r.left_over + round(6 * avg(greatest(110, run) - greatest(80, run - reports / 2)), 1) AS room_half_reports,
       r.one_goal AS average_goal
FROM x CROSS JOIN room AS r
GROUP BY r.left_over, r.one_goal;

\echo '== Q6. The same extract, asked for again: busiest months'
SELECT t.title,
       count(*) AS times_asked,
       (min(t.created_at) AT TIME ZONE 'Australia/Sydney')::date AS first_asked,
       (max(t.created_at) AT TIME ZONE 'Australia/Sydney')::date AS last_asked
FROM worklog.wl_tickets AS t
WHERE t.title LIKE 'Finance extract:%'
  AND t.created_at < TIMESTAMP '2025-12-10 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY t.title
HAVING count(*) >= 5
ORDER BY times_asked DESC, first_asked;

\echo '== Q7. After the story: handmade reports asked for from 10 to 31 December'
SELECT count(*) AS asked,
       count(*) FILTER (WHERE t.title LIKE 'Finance extract:%') AS finance_extracts,
       count(*) FILTER (WHERE t.outcome_status = 'done') AS done,
       (SELECT sum(e.hours) FROM worklog.wl_time_entries AS e
        WHERE e.lane = 'run' AND e.work_date >= DATE '2025-12-10') AS all_run_hours
FROM worklog.wl_tickets AS t
WHERE t.work_type = 'adhoc_request'
  AND t.created_at >= TIMESTAMP '2025-12-10 09:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Check for DF8-21-A. The goals of Sprints 13 to 24 only'
WITH goal AS (
    SELECT t.sprint_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'project'
      AND e.work_date < DATE '2025-12-10'
    GROUP BY t.sprint_id
)
SELECT count(*) AS goals,
       round(avg(hours), 1) AS average,
       round(6 * 193 / avg(hours), 1) AS goals_that_fit,
       round(8 * avg(hours)) AS hours_for_eight,
       round(8 * avg(hours)) - 6 * 193 AS hours_short
FROM goal
WHERE sprint_id > 12;
