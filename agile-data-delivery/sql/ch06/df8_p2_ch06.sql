-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p2_ch06.sql: Chapter 6, Turn an agreed business question into a testable data story
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p2_ch06.sql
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

\echo '== Q2. What stopped planned cards before 11 June 2025?'
SELECT b.blocker_type, count(*) AS blockers
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.lane = 'project'
  AND (b.opened_at AT TIME ZONE 'Australia/Sydney')::date < DATE '2025-06-11'
GROUP BY b.blocker_type
ORDER BY blockers DESC, b.blocker_type;

\echo '== Q3. Who could clear the unclear requirements, and how long did it take?'
SELECT COALESCE(b.owner_team, 'All') AS who_can_clear_it,
       count(*)                      AS cards_stopped,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM b.resolved_at - b.opened_at)) / 86400)::numeric, 1)
                                     AS median_days
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.lane = 'project'
  AND b.blocker_type = 'unclear_requirement'
  AND (b.opened_at AT TIME ZONE 'Australia/Sydney')::date < DATE '2025-06-11'
GROUP BY ROLLUP (b.owner_team)
ORDER BY cards_stopped, who_can_clear_it DESC;

\echo '== Q4. Did building start before the field definitions were agreed? Sprints 1 to 11'
SELECT count(*)                                             AS build_cards,
       count(*) FILTER (WHERE b.started_at < d.closed_at)   AS started_first
FROM worklog.wl_tickets AS b
JOIN worklog.wl_tickets AS d
  ON d.sprint_id = b.sprint_id
 AND d.title LIKE 'Agree field definitions%'
WHERE b.sprint_id <= 11
  AND (b.title LIKE 'Build the capture job%' OR b.title LIKE 'Build the core table%');

\echo '== Q5. One question, three answers (five invented orders)'
WITH sample (order_id, store, goods, discount, delivery_fee, item_lines) AS (
    VALUES (1, 'Parramatta', 60.00, 0.00, 0.00, 2),
           (2, 'Online',     80.00, 5.00, 9.95, 3),
           (3, 'Online',     45.00, 0.00, 9.95, 1),
           (4, 'Perth',     120.00, 10.00, 0.00, 4),
           (5, 'Online',     35.00, 0.00, 9.95, 1)
)
SELECT sum(goods - discount)                              AS goods_total,
       round(avg(goods - discount), 2)                    AS avg_goods_only,
       round(avg(goods - discount + delivery_fee), 2)     AS avg_with_delivery,
       round(100 * (avg(goods - discount + delivery_fee)
                  / avg(goods - discount) - 1), 1)        AS pct_jump,
       round(sum((goods - discount) * item_lines)
           / sum(item_lines), 2)                          AS avg_at_item_grain
FROM sample;

\echo '== Q6. The agreed grain: one row per store per trading day'
WITH sample (order_id, store, goods, discount, delivery_fee, item_lines) AS (
    VALUES (1, 'Parramatta', 60.00, 0.00, 0.00, 2),
           (2, 'Online',     80.00, 5.00, 9.95, 3),
           (3, 'Online',     45.00, 0.00, 9.95, 1),
           (4, 'Perth',     120.00, 10.00, 0.00, 4),
           (5, 'Online',     35.00, 0.00, 9.95, 1)
)
SELECT store,
       count(*)                        AS orders,
       sum(goods - discount)           AS goods_value,
       sum(delivery_fee)               AS delivery_value,
       round(avg(goods - discount), 2) AS avg_goods_per_order
FROM sample
GROUP BY store
ORDER BY store;

\echo '== Q7. What happened on and after 1 July?'
SELECT t.ticket_id,
       t.title,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS opened,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')  AS closed,
       (SELECT sum(e.hours) FROM worklog.wl_time_entries AS e
         WHERE e.ticket_id = t.ticket_id)                                      AS hours
FROM worklog.wl_tickets AS t
WHERE t.sbt_event_ref = 'order_total_change'
  AND t.lane = 'run'
ORDER BY t.created_at;

\echo '== Q8. The unplanned hours, and how fast users were told'
SELECT (SELECT sum(e.hours)
          FROM worklog.wl_time_entries AS e
          JOIN worklog.wl_tickets AS t USING (ticket_id)
         WHERE t.sbt_event_ref = 'order_total_change'
           AND t.lane = 'run')                                       AS unplanned_hours,
       round(extract(epoch FROM i.users_notified_at - i.detected_at) / 60) AS minutes_to_tell_users
FROM worklog.wl_incidents AS i
WHERE i.sbt_event_ref = 'order_total_change';

\echo '== Q9. Which planned cards were waiting for Finance?'
SELECT t.ticket_id,
       t.title,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')         AS card_closed,
       b.blocker_type,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')   AS opened,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS cleared
FROM worklog.wl_tickets AS t
LEFT JOIN worklog.wl_blockers AS b
  ON b.ticket_id = t.ticket_id AND b.owner_team = 'Finance'
WHERE t.sprint_id = 13
  AND (b.blocker_id IS NOT NULL OR t.title LIKE 'Agree field definitions%')
ORDER BY t.ticket_id;

\echo '== Check for DF8-06-A. Unclear requirements on planned cards, before and after'
SELECT CASE WHEN (b.opened_at AT TIME ZONE 'Australia/Sydney')::date < DATE '2025-06-11'
            THEN '1 Before 11 June' ELSE '2 From 11 June' END AS period,
       count(*)                                               AS blockers,
       count(*) FILTER (WHERE b.owner_team = 'Finance')       AS finance,
       count(*) FILTER (WHERE b.owner_team = 'Marketing')     AS marketing,
       count(*) FILTER (WHERE b.owner_team = 'Trading')       AS trading,
       count(*) FILTER (WHERE b.owner_team NOT IN ('Finance', 'Marketing', 'Trading')) AS others
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.lane = 'project'
  AND b.blocker_type = 'unclear_requirement'
GROUP BY 1
ORDER BY 1;

\echo '== Check for DF8-06-A. Planned cards created in each period'
SELECT CASE WHEN (created_at AT TIME ZONE 'Australia/Sydney')::date < DATE '2025-06-11'
            THEN '1 Before 11 June' ELSE '2 From 11 June' END AS period,
       count(*) AS planned_cards
FROM worklog.wl_tickets
WHERE lane = 'project'
GROUP BY 1
ORDER BY 1;

\echo '== Check for DF8-06-B. The three cards'
SELECT ticket_id, title, sprint_id AS sprint, lifecycle_stage, product_area
FROM worklog.wl_tickets
WHERE ticket_id IN ('DT-0283', 'DT-0381', 'DT-0404')
ORDER BY ticket_id;

\echo '== Check for DF8-06-C. When did the supplier file lose columns?'
SELECT t.ticket_id,
       to_char(i.detected_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS detected
FROM worklog.wl_incidents AS i
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.title = 'Supplier file missing columns'
ORDER BY i.detected_at;
