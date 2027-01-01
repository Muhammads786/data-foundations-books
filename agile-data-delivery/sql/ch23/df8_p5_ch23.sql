-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p5_ch23.sql: Chapter 23, Run SBT's quarterly data delivery plan from intake to sign-off (Capstone)
-- Chapter file version: v0.3. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p5_ch23.sql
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

\echo '== Q2. What is already open at 09:00 on Monday 29 September?'
SELECT t.ticket_id, t.title, t.lane,
       round((extract(epoch FROM TIMESTAMP '2025-09-29 09:00' AT TIME ZONE 'Australia/Sydney'
                                 - t.started_at) / 86400)::numeric, 1) AS days_since_start
FROM worklog.wl_tickets AS t
WHERE t.started_at < TIMESTAMP '2025-09-29 09:00' AT TIME ZONE 'Australia/Sydney'
  AND (t.closed_at IS NULL
       OR t.closed_at >= TIMESTAMP '2025-09-29 09:00' AT TIME ZONE 'Australia/Sydney')
ORDER BY t.lane, t.ticket_id;

\echo '== Q3. What do Sprints 1 to 19 say about room?'
WITH per_sprint AS (
    SELECT s.sprint_id,
           sum(e.hours) AS all_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'run') AS run_hours,
           coalesce(sum(e.hours) FILTER (WHERE t.lane = 'project'
                                           AND t.sprint_id < s.sprint_id), 0) AS old_card_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
    JOIN worklog.wl_tickets AS t USING (ticket_id)
    WHERE s.sprint_id <= 19
    GROUP BY s.sprint_id
)
SELECT round(avg(all_hours), 1) AS average_all_hours,
       round(avg(run_hours), 1) AS average_run_hours,
       round((percentile_cont(0.75) WITHIN GROUP (ORDER BY run_hours))::numeric, 1)
           AS three_in_four_run,
       max(run_hours) AS highest_run,
       round(avg(old_card_hours) FILTER (WHERE sprint_id > 1), 1) AS average_carry_over
FROM per_sprint;

\echo '== Q4. Does the plan fit? Five goals, five sprints, a reserve of 110'
WITH goal AS (
    SELECT t.sprint_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'project' AND t.sprint_id <= 18
      AND e.work_date < DATE '2025-09-29'
    GROUP BY t.sprint_id
)
SELECT round(avg(hours), 1) AS average_goal,
       round(5 * 300.9, 1) AS all_hours,
       5 * 110 AS reserve,
       32.3 AS carry_over,
       round(5 * 300.9 - 5 * 110 - 32.3, 1) AS room_for_goals,
       round(5 * avg(hours), 1) AS five_goals_need,
       round(5 * avg(hours) - (5 * 300.9 - 5 * 110 - 32.3), 1) AS short_by
FROM goal;

\echo '== Q4, part 2. Does the plan fit each sprint? 300.9 hours less the reserve of 110'
WITH plan (sprint_id, work, hours) AS (
    VALUES (20, 'Old cards and the roster slice', 32.3 + 145), (21, 'Freight cost', 210.8),
           (22, 'Peak dashboard', 210.8), (23, 'Month-end close pack', 210.8),
           (24, 'Retention slice', 145)
)
SELECT sprint_id, work, hours AS hours_needed, 300.9 - 110 AS room,
       sum(300.9 - 110 - hours) OVER (ORDER BY sprint_id) AS ahead_or_behind
FROM plan
ORDER BY sprint_id;

\echo '== Q5. What can history say about releases, incidents, and waiting?'
WITH rel AS (
    SELECT count(*) AS releases,
           count(*) FILTER (WHERE (t.closed_at AT TIME ZONE 'Australia/Sydney')::date <= s.end_date)
               AS on_time
    FROM worklog.wl_tickets AS t JOIN worklog.wl_sprints AS s USING (sprint_id)
    WHERE t.work_type = 'release' AND t.sprint_id <= 19
), inc AS (
    SELECT count(*) AS incidents, count(*) FILTER (WHERE severity = 'Sev-1') AS sev_1
    FROM worklog.wl_incidents
    WHERE detected_at >= TIMESTAMP '2025-01-06' AT TIME ZONE 'Australia/Sydney'
      AND detected_at <  TIMESTAMP '2025-09-29' AT TIME ZONE 'Australia/Sydney'
), flow AS (
    SELECT count(*) AS standard_done,
           count(*) FILTER (WHERE closed_at - created_at <= INTERVAL '7 days') AS in_seven_days
    FROM worklog.wl_tickets
    WHERE lane = 'run' AND class_of_service = 'standard' AND outcome_status = 'done'
      AND created_at >= TIMESTAMP '2025-01-06' AT TIME ZONE 'Australia/Sydney'
      AND closed_at  <  TIMESTAMP '2025-09-29' AT TIME ZONE 'Australia/Sydney'
)
SELECT releases, on_time, round(5.0 * on_time / releases, 1) AS on_time_of_next_5,
       incidents, sev_1, round(5.0 * incidents / 19, 1) AS incidents_in_5_sprints,
       standard_done, round(100.0 * in_seven_days / standard_done, 1) AS pct_in_seven_days
FROM rel, inc, flow;

\echo '== Q6. What happened, sprint by sprint'
WITH daily AS (
    SELECT s.sprint_id, e.work_date,
           sum(sum(e.hours)) OVER (PARTITION BY s.sprint_id ORDER BY e.work_date) AS so_far
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
    WHERE e.lane = 'run' AND s.sprint_id >= 20
    GROUP BY s.sprint_id, e.work_date
), alarm AS (
    SELECT sprint_id,
           min(work_date) FILTER (WHERE so_far >= 80) AS reached_80,
           min(work_date) FILTER (WHERE so_far > 110) AS passed_110
    FROM daily GROUP BY sprint_id
), hours AS (
    SELECT s.sprint_id,
           sum(e.hours) FILTER (WHERE e.lane = 'run') AS run_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'project') AS project_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
    WHERE s.sprint_id >= 20
    GROUP BY s.sprint_id
)
SELECT s.sprint_id, h.run_hours, h.project_hours, a.reached_80, a.passed_110,
       s.planned_items, s.completed_items, s.end_date,
       (r.closed_at AT TIME ZONE 'Australia/Sydney')::date AS released
FROM worklog.wl_sprints AS s
JOIN hours AS h USING (sprint_id)
JOIN alarm AS a USING (sprint_id)
JOIN worklog.wl_tickets AS r ON r.sprint_id = s.sprint_id AND r.work_type = 'release'
ORDER BY s.sprint_id;

\echo '== Q7. When were the last migration cards finished?'
SELECT t.ticket_id, t.title,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date AS closed,
       coalesce(sum(e.hours) FILTER (WHERE e.work_date >= DATE '2025-09-29'), 0)
           AS hours_from_29_september,
       coalesce((SELECT string_agg(b.owner_team, ', ') FROM worklog.wl_blockers AS b
                 WHERE b.ticket_id = t.ticket_id), 'Nobody') AS waited_for
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.lane = 'project' AND t.sprint_id = 19
  AND t.closed_at >= TIMESTAMP '2025-09-29 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY t.ticket_id, t.title, t.closed_at
ORDER BY t.closed_at;

\echo '== Q8. Sprint 22, day by day'
SELECT e.work_date, to_char(e.work_date, 'Dy') AS day,
       sum(e.hours) AS run_hours,
       sum(sum(e.hours)) OVER (ORDER BY e.work_date) AS so_far,
       coalesce(sum(e.hours) FILTER (WHERE t.sbt_event_ref = 'freezer_failure'), 0) AS freezer_hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.lane = 'run' AND e.work_date BETWEEN DATE '2025-10-27' AND DATE '2025-11-09'
GROUP BY e.work_date
ORDER BY e.work_date;

\echo '== Q9. Which planned cards could have waited at 17:00 on Thursday 6 November?'
SELECT t.ticket_id, t.title, b.owner_team AS waiting_for,
       (b.opened_at AT TIME ZONE 'Australia/Sydney')::date AS stopped_on
FROM worklog.wl_tickets AS t
LEFT JOIN worklog.wl_blockers AS b
  ON b.ticket_id = t.ticket_id
 AND b.opened_at <= TIMESTAMP '2025-11-06 17:00' AT TIME ZONE 'Australia/Sydney'
 AND b.resolved_at > TIMESTAMP '2025-11-06 17:00' AT TIME ZONE 'Australia/Sydney'
WHERE t.lane = 'project'
  AND t.started_at <= TIMESTAMP '2025-11-06 17:00' AT TIME ZONE 'Australia/Sydney'
  AND t.closed_at > TIMESTAMP '2025-11-06 17:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.ticket_id;

\echo '== Q10. Incidents, 29 September to 7 December'
SELECT i.ticket_id, i.severity,
       to_char(i.detected_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS detected,
       CASE WHEN i.users_notified_at IS NULL THEN 'Not recorded'
            ELSE round(extract(epoch FROM i.users_notified_at - i.detected_at) / 60)::text
       END AS minutes_to_first_message,
       i.root_cause_tag
FROM worklog.wl_incidents AS i
WHERE i.detected_at >= TIMESTAMP '2025-09-29' AT TIME ZONE 'Australia/Sydney'
  AND i.detected_at <  TIMESTAMP '2025-12-08' AT TIME ZONE 'Australia/Sydney'
ORDER BY i.detected_at;

\echo '== Q11. Reports retired, 29 September to 7 December'
SELECT t.ticket_id, t.title,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS asked,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS closed,
       (SELECT sum(e.hours) FROM worklog.wl_time_entries AS e
        WHERE e.ticket_id = t.ticket_id) AS hours,
       (SELECT string_agg(b.owner_team, ', ') FROM worklog.wl_blockers AS b
        WHERE b.ticket_id = t.ticket_id) AS waited_for
FROM worklog.wl_tickets AS t
WHERE t.work_type = 'retirement'
  AND t.created_at >= TIMESTAMP '2025-09-29' AT TIME ZONE 'Australia/Sydney'
  AND t.created_at <  TIMESTAMP '2025-12-08' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.created_at;

\echo '== Q12. The plan against the quarter, Sprints 20 to 24'
WITH per_sprint AS (
    SELECT s.sprint_id, sum(e.hours) AS all_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'run') AS run_hours,
           sum(e.hours) FILTER (WHERE e.lane = 'project') AS project_hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
    WHERE s.sprint_id >= 20
    GROUP BY s.sprint_id
), flow AS (
    SELECT count(*) AS asked,
           count(*) FILTER (WHERE outcome_status = 'done'
                              AND closed_at - created_at <= INTERVAL '7 days') AS in_seven_days
    FROM worklog.wl_tickets
    WHERE lane = 'run' AND class_of_service = 'standard' AND outcome_status = 'done'
      AND created_at >= TIMESTAMP '2025-09-29' AT TIME ZONE 'Australia/Sydney'
      AND created_at <  TIMESTAMP '2025-12-08' AT TIME ZONE 'Australia/Sydney'
), goals AS (
    SELECT sum(e.hours) AS goal_hours
    FROM worklog.wl_time_entries AS e JOIN worklog.wl_tickets AS t USING (ticket_id)
    WHERE t.lane = 'project' AND t.sprint_id >= 20 AND e.work_date <= DATE '2025-12-07'
)
SELECT sum(all_hours) AS all_hours,
       sum(run_hours) AS run_hours,
       count(*) FILTER (WHERE run_hours > 110) AS sprints_over_reserve,
       sum(project_hours) AS project_hours,
       (SELECT goal_hours FROM goals) AS hours_on_the_five_goals,
       (SELECT asked FROM flow) AS standard_done,
       (SELECT round(100.0 * in_seven_days / asked, 1) FROM flow) AS pct_in_seven_days
FROM per_sprint;

\echo '== Q13. Evidence for sign-off, by lifecycle stage, 29 September to 7 December'
SELECT t.lifecycle_stage,
       count(*) FILTER (WHERE t.lane = 'project') AS planned_cards_closed,
       count(*) FILTER (WHERE t.lane = 'run') AS daily_tickets_closed,
       (SELECT count(*) FROM worklog.wl_tickets AS o
        WHERE o.lifecycle_stage = t.lifecycle_stage
          AND o.created_at < TIMESTAMP '2025-12-08' AT TIME ZONE 'Australia/Sydney'
          AND (o.closed_at IS NULL
               OR o.closed_at >= TIMESTAMP '2025-12-08' AT TIME ZONE 'Australia/Sydney')) AS still_open
FROM worklog.wl_tickets AS t
WHERE t.outcome_status = 'done'
  AND t.closed_at >= TIMESTAMP '2025-09-29' AT TIME ZONE 'Australia/Sydney'
  AND t.closed_at <  TIMESTAMP '2025-12-08' AT TIME ZONE 'Australia/Sydney'
GROUP BY t.lifecycle_stage
ORDER BY array_position(ARRAY['source', 'capture', 'store', 'process', 'serve',
                              'retain_or_delete'], t.lifecycle_stage);

\echo '== Q14. After the story: the whole year in both lanes'
WITH parts AS (
    SELECT * FROM (VALUES
        (1, 'January to March',    DATE '2025-01-01', DATE '2025-03-31'),
        (2, 'April to June',       DATE '2025-04-01', DATE '2025-06-30'),
        (3, 'July to September',   DATE '2025-07-01', DATE '2025-09-30'),
        (4, 'October to December', DATE '2025-10-01', DATE '2025-12-31'))
        AS v(n, period, first_day, last_day)
)
SELECT p.period,
       (SELECT sum(e.hours) FROM worklog.wl_time_entries AS e
        WHERE e.lane = 'project' AND e.work_date BETWEEN p.first_day AND p.last_day) AS project_hours,
       (SELECT sum(e.hours) FROM worklog.wl_time_entries AS e
        WHERE e.lane = 'run' AND e.work_date BETWEEN p.first_day AND p.last_day) AS run_hours,
       (SELECT count(*) FROM worklog.wl_tickets AS t
        WHERE t.work_type = 'release'
          AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
              BETWEEN p.first_day AND p.last_day) AS releases,
       (SELECT count(*) FROM worklog.wl_incidents AS i
        WHERE (i.detected_at AT TIME ZONE 'Australia/Sydney')::date
              BETWEEN p.first_day AND p.last_day) AS incidents
FROM parts AS p
ORDER BY p.n;

\echo '== Q15. What was still open when the year ended?'
SELECT ticket_id, title, class_of_service,
       to_char(created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS asked,
       CASE WHEN started_at IS NULL THEN 'No' ELSE 'Yes' END AS started
FROM worklog.wl_tickets
WHERE outcome_status = 'open'
ORDER BY ticket_id;

\echo '== Check for DF8-23-A. The same plan, with the average in place of the reserve'
WITH goal AS (
    SELECT t.sprint_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'project' AND t.sprint_id <= 18
      AND e.work_date < DATE '2025-09-29'
    GROUP BY t.sprint_id
), run AS (
    SELECT s.sprint_id, sum(e.hours) AS hours
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_time_entries AS e ON e.work_date BETWEEN s.start_date AND s.end_date
    WHERE e.lane = 'run'
    GROUP BY s.sprint_id
)
SELECT v.reserve,
       round(5 * 300.9 - 5 * v.reserve - 32.3, 1) AS room_for_goals,
       round(5 * (SELECT avg(hours) FROM goal) - (5 * 300.9 - 5 * v.reserve - 32.3), 1) AS short_by,
       (SELECT count(*) FROM run WHERE sprint_id <= 19 AND hours > v.reserve) AS over_in_sprints_1_to_19,
       (SELECT count(*) FROM run WHERE sprint_id >= 20 AND hours > v.reserve) AS over_in_sprints_20_to_24
FROM (VALUES (90.2), (110.0)) AS v(reserve)
ORDER BY v.reserve;
