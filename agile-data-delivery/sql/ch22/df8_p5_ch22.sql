-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p5_ch22.sql: Chapter 22, Know when not to scale, and how to coordinate when you must
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p5_ch22.sql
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

\echo '== Q2. Whose work is it? The busiest role for each kind of work, Sprints 1 to 24'
WITH h AS (
    SELECT t.work_type, m.role, sum(e.hours) AS hours,
           round(100 * sum(e.hours) / sum(sum(e.hours)) OVER (PARTITION BY t.work_type), 1) AS pct
    FROM worklog.wl_time_entries AS e
    JOIN worklog.wl_tickets AS t USING (ticket_id)
    JOIN worklog.wl_team_members AS m USING (member_id)
    WHERE e.work_date BETWEEN DATE '2025-01-06' AND DATE '2025-12-07'
    GROUP BY t.work_type, m.role
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY work_type ORDER BY hours DESC, role) AS place
    FROM h
)
SELECT work_type, role, pct AS pct_of_that_work
FROM ranked
WHERE place = 1
ORDER BY pct DESC;

\echo '== Q3. How many people worked on one planned card? Cards closed before 15 December'
WITH people AS (
    SELECT t.ticket_id, count(DISTINCT e.member_id) AS n
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'project'
      AND t.closed_at < TIMESTAMP '2025-12-15 09:00' AT TIME ZONE 'Australia/Sydney'
    GROUP BY t.ticket_id
)
SELECT count(*) AS cards,
       count(*) FILTER (WHERE n = 1) AS one_person,
       count(*) FILTER (WHERE n = 2) AS two_people,
       count(*) FILTER (WHERE n >= 3) AS three_or_more,
       round(100.0 * count(*) FILTER (WHERE n >= 3) / count(*), 1) AS pct_three_or_more
FROM people;

\echo '== Q4. One shared reserve, or three small ones? Run-lane hours, Sprints 1 to 24'
WITH work AS (
    SELECT s.sprint_id, e.hours,
           CASE WHEN t.product_area IN ('Trading reporting', 'Customer and loyalty',
                                        'Online store feed') THEN 'Sales'
                WHEN t.product_area IN ('Supplier feed', 'Inventory and cold chain')
                     THEN 'Supply'
                ELSE 'Finance and platform' END AS squad
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
    JOIN worklog.wl_tickets AS t USING (ticket_id)
    WHERE e.lane = 'run'
), per_group AS (
    SELECT squad, sprint_id, sum(hours) AS hours FROM work GROUP BY squad, sprint_id
    UNION ALL
    SELECT 'One team', sprint_id, sum(hours) FROM work GROUP BY sprint_id
), reserve AS (
    SELECT squad, percentile_cont(0.75) WITHIN GROUP (ORDER BY hours) AS hours
    FROM per_group GROUP BY squad
)
SELECT p.squad,
       round(avg(p.hours), 1) AS average,
       round(r.hours::numeric, 1) AS reserve,
       max(p.hours) AS highest,
       count(*) FILTER (WHERE p.hours > r.hours) AS sprints_over_of_24
FROM per_group AS p JOIN reserve AS r USING (squad)
GROUP BY p.squad, r.hours
ORDER BY p.squad = 'One team', average DESC;

\echo '== Q4, part 2. In how many sprints did at least one squad run over?'
WITH per_squad AS (
    SELECT s.sprint_id, sum(e.hours) AS hours,
           CASE WHEN t.product_area IN ('Trading reporting', 'Customer and loyalty',
                                        'Online store feed') THEN 'Sales'
                WHEN t.product_area IN ('Supplier feed', 'Inventory and cold chain')
                     THEN 'Supply'
                ELSE 'Finance and platform' END AS squad
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
    JOIN worklog.wl_tickets AS t USING (ticket_id)
    WHERE e.lane = 'run'
    GROUP BY s.sprint_id, squad
), reserve AS (
    SELECT squad, percentile_cont(0.75) WITHIN GROUP (ORDER BY hours) AS hours
    FROM per_squad GROUP BY squad
)
SELECT (SELECT round(sum(hours)::numeric, 1) FROM reserve) AS three_reserves_together,
       count(DISTINCT p.sprint_id) FILTER (WHERE p.hours > r.hours) AS sprints_with_a_squad_over
FROM per_squad AS p JOIN reserve AS r USING (squad);

\echo '== Q5. Who could clear the stops? All blockers opened before 15 December'
SELECT CASE WHEN owner_team = 'Data Team' THEN 'Our own team' ELSE 'Another team' END AS cleared_by,
       count(*) AS stops,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
FROM worklog.wl_blockers
WHERE opened_at < TIMESTAMP '2025-12-15 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY 1
ORDER BY stops DESC;

\echo '== Q6. After the story: run-lane hours by squad, 8 to 31 December'
SELECT CASE WHEN t.product_area IN ('Trading reporting', 'Customer and loyalty',
                                    'Online store feed') THEN 'Sales'
            WHEN t.product_area IN ('Supplier feed', 'Inventory and cold chain')
                 THEN 'Supply'
            ELSE 'Finance and platform' END AS squad,
       sum(e.hours) AS run_hours,
       round(100 * sum(e.hours) / sum(sum(e.hours)) OVER (), 1) AS pct
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.lane = 'run' AND e.work_date BETWEEN DATE '2025-12-08' AND DATE '2025-12-31'
GROUP BY squad
ORDER BY run_hours DESC;

\echo '== Check for DF8-22-A. Two squads: Sales with Supply, and Finance and platform'
WITH per_squad AS (
    SELECT s.sprint_id, sum(e.hours) AS hours,
           CASE WHEN t.product_area IN ('Finance close', 'Data platform')
                THEN 'Finance and platform' ELSE 'Sales and supply' END AS squad
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
    JOIN worklog.wl_tickets AS t USING (ticket_id)
    WHERE e.lane = 'run'
    GROUP BY s.sprint_id, squad
), reserve AS (
    SELECT squad, percentile_cont(0.75) WITHIN GROUP (ORDER BY hours) AS hours
    FROM per_squad GROUP BY squad
)
SELECT p.squad,
       round(avg(p.hours), 1) AS average,
       round(r.hours::numeric, 1) AS reserve,
       count(*) FILTER (WHERE p.hours > r.hours) AS sprints_over_of_24,
       (SELECT round(sum(hours)::numeric, 1) FROM reserve) AS both_reserves,
       (SELECT count(DISTINCT q.sprint_id) FROM per_squad AS q JOIN reserve AS z USING (squad)
        WHERE q.hours > z.hours) AS sprints_with_either_over
FROM per_squad AS p JOIN reserve AS r USING (squad)
GROUP BY p.squad, r.hours
ORDER BY p.squad;
