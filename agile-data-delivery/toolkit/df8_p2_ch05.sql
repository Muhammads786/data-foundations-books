-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p2_ch05.sql: Chapter 5, Choose what to build
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p2_ch05.sql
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

\echo '== Q2. Which business areas did the first 19 goals serve?'
SELECT t.product_area,
       count(*)                                             AS goals,
       string_agg(s.sprint_id::text, ', ' ORDER BY s.sprint_id) AS sprints
FROM worklog.wl_sprints AS s
JOIN worklog.wl_tickets AS t USING (sprint_id)
WHERE t.work_type = 'release'
  AND s.sprint_id <= 19
GROUP BY t.product_area
ORDER BY goals DESC, t.product_area;

\echo '== Q3. Hours on handmade figures, January to August 2025'
SELECT to_char(e.work_date, 'YYYY-MM') AS month,
       COALESCE(sum(e.hours) FILTER (
           WHERE t.title LIKE 'Finance extract:%'
              OR t.title LIKE 'Reconcile % totals with Finance'), 0) AS finance_hours,
       COALESCE(sum(e.hours) FILTER (
           WHERE t.title LIKE 'One-off promotion numbers%'), 0)      AS promotion_hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.work_date BETWEEN DATE '2025-01-01' AND DATE '2025-08-31'
GROUP BY 1
ORDER BY 1;

\echo '== Q4. What does an average month of waiting cost in team hours?'
SELECT sum(e.hours) FILTER (
           WHERE t.title LIKE 'Finance extract:%'
              OR t.title LIKE 'Reconcile % totals with Finance')     AS finance_hours,
       round(sum(e.hours) FILTER (
           WHERE t.title LIKE 'Finance extract:%'
              OR t.title LIKE 'Reconcile % totals with Finance') / 8, 1)  AS finance_per_month,
       sum(e.hours) FILTER (
           WHERE t.title LIKE 'One-off promotion numbers%')          AS promotion_hours,
       round(sum(e.hours) FILTER (
           WHERE t.title LIKE 'One-off promotion numbers%') / 8, 1)  AS promotion_per_month,
       count(*) FILTER (
           WHERE t.lane = 'run' AND t.title ILIKE '%freight%')       AS freight_entries
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE e.work_date BETWEEN DATE '2025-01-01' AND DATE '2025-08-31';

\echo '== Q5. When did past releases arrive, compared with the end of their sprint?'
SELECT count(*)                                        AS releases,
       count(*) FILTER (WHERE days_after_end > 0)      AS late,
       max(days_after_end)                             AS most_days_late
FROM (
    SELECT (t.closed_at AT TIME ZONE 'Australia/Sydney')::date - s.end_date AS days_after_end
    FROM worklog.wl_sprints AS s
    JOIN worklog.wl_tickets AS t USING (sprint_id)
    WHERE t.work_type = 'release'
      AND s.sprint_id <= 18
) AS r;

\echo '== Q6. Six possible orders and what each delay costs (A$, invented rates)'
WITH slot AS (
    SELECT sprint_id - 20 AS slot, end_date
    FROM worklog.wl_sprints
    WHERE sprint_id BETWEEN 21 AND 23
), plan (delivery_order, freight_slot, close_slot, peak_slot) AS (
    VALUES ('Freight, Close, Peak', 1, 2, 3),
           ('Freight, Peak, Close', 1, 3, 2),
           ('Close, Freight, Peak', 2, 1, 3),
           ('Close, Peak, Freight', 3, 1, 2),
           ('Peak, Freight, Close', 2, 3, 1),
           ('Peak, Close, Freight', 3, 2, 1)
), run AS (
    SELECT p.delivery_order, slip.days,
           f.end_date + CASE WHEN p.freight_slot = 3 THEN slip.days ELSE 0 END AS freight_ready,
           c.end_date + CASE WHEN p.close_slot = 3 THEN slip.days ELSE 0 END   AS close_ready,
           k.end_date + CASE WHEN p.peak_slot = 3 THEN slip.days ELSE 0 END    AS peak_ready
    FROM plan AS p
    JOIN slot AS f ON f.slot = p.freight_slot
    JOIN slot AS c ON c.slot = p.close_slot
    JOIN slot AS k ON k.slot = p.peak_slot
    CROSS JOIN (VALUES (0), (14)) AS slip (days)
), cost AS (
    SELECT delivery_order, days,
           3000 * (freight_ready - DATE '2025-10-12') / 7               -- each week
         + 3200 * ((close_ready >= DATE '2025-10-31')::int
                 + (close_ready >= DATE '2025-11-30')::int)               -- each month-end missed
         + 8000 * greatest(0, (peak_ready - DATE '2025-11-30') / 7) AS dollars  -- each week from 1 December
    FROM run
)
SELECT delivery_order,
       max(dollars) FILTER (WHERE days = 0)  AS cost_on_time,
       max(dollars) FILTER (WHERE days = 14) AS cost_if_last_slips
FROM cost
GROUP BY delivery_order
ORDER BY cost_on_time, cost_if_last_slips;

\echo '== Q7. The same six orders if the freight estimate is halved'
WITH slot AS (
    SELECT sprint_id - 20 AS slot, end_date
    FROM worklog.wl_sprints
    WHERE sprint_id BETWEEN 21 AND 23
), plan (delivery_order, freight_slot, close_slot, peak_slot) AS (
    VALUES ('Freight, Close, Peak', 1, 2, 3),
           ('Freight, Peak, Close', 1, 3, 2),
           ('Close, Freight, Peak', 2, 1, 3),
           ('Close, Peak, Freight', 3, 1, 2),
           ('Peak, Freight, Close', 2, 3, 1),
           ('Peak, Close, Freight', 3, 2, 1)
), run AS (
    SELECT p.delivery_order, slip.days,
           f.end_date + CASE WHEN p.freight_slot = 3 THEN slip.days ELSE 0 END AS freight_ready,
           c.end_date + CASE WHEN p.close_slot = 3 THEN slip.days ELSE 0 END   AS close_ready,
           k.end_date + CASE WHEN p.peak_slot = 3 THEN slip.days ELSE 0 END    AS peak_ready
    FROM plan AS p
    JOIN slot AS f ON f.slot = p.freight_slot
    JOIN slot AS c ON c.slot = p.close_slot
    JOIN slot AS k ON k.slot = p.peak_slot
    CROSS JOIN (VALUES (0), (14)) AS slip (days)
), cost AS (
    SELECT delivery_order, days,
           1500 * (freight_ready - DATE '2025-10-12') / 7               -- each week
         + 3200 * ((close_ready >= DATE '2025-10-31')::int
                 + (close_ready >= DATE '2025-11-30')::int)               -- each month-end missed
         + 8000 * greatest(0, (peak_ready - DATE '2025-11-30') / 7) AS dollars  -- each week from 1 December
    FROM run
)
SELECT delivery_order,
       max(dollars) FILTER (WHERE days = 0)  AS cost_on_time,
       max(dollars) FILTER (WHERE days = 14) AS cost_if_last_slips
FROM cost
GROUP BY delivery_order
ORDER BY cost_on_time, cost_if_last_slips;

\echo '== Q8. What did the team do in the end?'
SELECT s.sprint_id AS sprint,
       t.title     AS release,
       s.end_date  AS sprint_end,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date AS released_on
FROM worklog.wl_sprints AS s
JOIN worklog.wl_tickets AS t USING (sprint_id)
WHERE t.work_type = 'release'
  AND s.sprint_id BETWEEN 21 AND 23
ORDER BY s.sprint_id;

\echo '== Q9. Did requests for handmade figures fall by December?'
SELECT to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'YYYY-MM') AS month,
       count(*) AS requests
FROM worklog.wl_tickets AS t
WHERE (t.title LIKE 'Finance extract:%' OR t.title LIKE 'One-off promotion numbers%')
  AND (t.created_at AT TIME ZONE 'Australia/Sydney')::date >= DATE '2025-09-01'
GROUP BY 1
ORDER BY 1;

\echo '== Check for DF8-05-A. The supplier duplicates, January to August 2025'
SELECT count(DISTINCT t.ticket_id)  AS tickets,
       sum(e.hours)                 AS hours,
       round(sum(e.hours) / 8, 1)   AS hours_per_month,
       round(sum(e.hours) / 8 * 90) AS dollars_per_month
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.title = 'Fix duplicate supplier rows'
  AND e.work_date BETWEEN DATE '2025-01-01' AND DATE '2025-08-31';

\echo '== Check for DF8-05-B. Cost of delay divided by duration'
WITH item (name, dollars_per_week, weeks) AS (
    VALUES ('Returns by supplier', 4000, 4),
           ('Voucher report', 2500, 1),
           ('Delivery times', 3000, 2)
), ranked AS (
    SELECT *, dollars_per_week / weeks AS cd3,
           sum(weeks) OVER (ORDER BY dollars_per_week / weeks DESC) AS ready_by_cd3,
           sum(weeks) OVER (ORDER BY dollars_per_week DESC)         AS ready_by_cost
    FROM item
)
SELECT COALESCE(name, 'Total')              AS item,
       CASE WHEN grouping(name) = 0 THEN max(cd3) END AS cost_per_week_of_work,
       sum(dollars_per_week * ready_by_cd3) AS cost_cd3_order,
       sum(dollars_per_week * ready_by_cost) AS cost_biggest_first
FROM ranked
GROUP BY ROLLUP (name)
ORDER BY grouping(name), max(cd3) DESC;
