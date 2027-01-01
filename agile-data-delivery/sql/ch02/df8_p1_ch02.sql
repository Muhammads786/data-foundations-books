-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p1_ch02.sql: Chapter 2, Map the full data lifecycle
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p1_ch02.sql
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

\echo '== Q2. Where does the work sit in the lifecycle?'
SELECT t.lifecycle_stage,
       count(DISTINCT t.ticket_id)                         AS tickets,
       sum(e.hours)                                        AS hours,
       round(100 * sum(e.hours) / sum(sum(e.hours)) OVER (), 1) AS pct_hours
FROM worklog.wl_tickets AS t
LEFT JOIN worklog.wl_time_entries AS e USING (ticket_id)
GROUP BY t.lifecycle_stage
ORDER BY array_position(ARRAY['source','capture','store','process','serve',
                              'retain_or_delete'], t.lifecycle_stage);

\echo '== Q3. How many of the 24 sprints planned a card for each stage?'
SELECT lifecycle_stage,
       count(DISTINCT sprint_id)       AS sprints_with_a_card,
       24 - count(DISTINCT sprint_id)  AS sprints_without
FROM worklog.wl_tickets
WHERE lane = 'project'
GROUP BY lifecycle_stage
ORDER BY array_position(ARRAY['source','capture','store','process','serve',
                              'retain_or_delete'], lifecycle_stage);

\echo '== Q4. Who carried the work at each stage?'
SELECT t.lifecycle_stage,
       count(DISTINCT m.role)  AS roles,
       string_agg(DISTINCT m.role, ', ' ORDER BY m.role) AS roles_that_owned_tickets
FROM worklog.wl_tickets AS t
JOIN worklog.wl_team_members AS m ON m.member_id = t.owner_id
GROUP BY t.lifecycle_stage
ORDER BY array_position(ARRAY['source','capture','store','process','serve',
                              'retain_or_delete'], t.lifecycle_stage);

\echo '== Q5. Sprint 17: the masked customer view, stage by stage'
SELECT t.lifecycle_stage  AS stage,
       t.ticket_id,
       t.title,
       m.role             AS ticket_owner,
       t.outcome_status   AS outcome,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS closed
FROM worklog.wl_tickets AS t
JOIN worklog.wl_team_members AS m ON m.member_id = t.owner_id
WHERE t.sprint_id = 17
ORDER BY array_position(ARRAY['source','capture','store','process','serve',
                              'retain_or_delete'], t.lifecycle_stage),
         t.ticket_id;

\echo '== Q6. What held the Sprint 17 release?'
SELECT t.ticket_id,
       s.end_date                                 AS promised_by,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date AS released_on,
       b.blocker_type,
       b.owner_team                               AS who_can_clear_it,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')   AS opened,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS cleared
FROM worklog.wl_tickets AS t
JOIN worklog.wl_sprints AS s USING (sprint_id)
JOIN worklog.wl_blockers AS b USING (ticket_id)
WHERE t.sprint_id = 17
  AND t.work_type = 'release';

\echo '== Q7. Deletion work in the run lane'
SELECT t.title,
       count(DISTINCT t.ticket_id)                                   AS tickets,
       count(DISTINCT t.ticket_id) FILTER (WHERE t.outcome_status = 'done') AS done,
       sum(e.hours)                                                  AS hours
FROM worklog.wl_tickets AS t
LEFT JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.lane = 'run'
  AND t.lifecycle_stage = 'retain_or_delete'
GROUP BY t.title
ORDER BY t.title;

\echo '== Q8. Deletion tickets that did not finish'
SELECT ticket_id, title, outcome_status,
       to_char(created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS created,
       to_char(closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')  AS closed
FROM worklog.wl_tickets
WHERE lane = 'run'
  AND lifecycle_stage = 'retain_or_delete'
  AND outcome_status <> 'done'
ORDER BY ticket_id;

\echo '== Check for DF8-02-A. Protect and govern tickets by lifecycle stage'
SELECT lifecycle_stage,
       count(*)                                      AS tickets,
       count(*) FILTER (WHERE work_type IN ('governance', 'access_request')
                           OR title = 'Renew source credentials') AS protect_or_govern
FROM worklog.wl_tickets
GROUP BY lifecycle_stage
ORDER BY array_position(ARRAY['source','capture','store','process','serve',
                              'retain_or_delete'], lifecycle_stage);

\echo '== Check for DF8-02-B. The returns cards in Sprint 14'
SELECT t.lifecycle_stage AS stage, t.ticket_id, t.title, m.role AS ticket_owner,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS closed
FROM worklog.wl_tickets AS t
JOIN worklog.wl_team_members AS m ON m.member_id = t.owner_id
WHERE t.sprint_id = 14
ORDER BY array_position(ARRAY['source','capture','store','process','serve',
                              'retain_or_delete'], t.lifecycle_stage),
         t.ticket_id;

\echo '== Check for DF8-02-C. Sprints with no retention card'
SELECT s.sprint_id, s.product_goal
FROM worklog.wl_sprints AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM worklog.wl_tickets AS t
    WHERE t.sprint_id = s.sprint_id
      AND t.lifecycle_stage = 'retain_or_delete')
ORDER BY s.sprint_id;

\echo '== Optional. The order from the chapter, if the Volume 1 database is here too'
SELECT to_regclass('raw.orders') IS NOT NULL AS has_vol1 \gset
\if :has_vol1
SELECT o.order_number,
       to_char(o.order_ts AT TIME ZONE 'UTC'
               AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS ordered_sydney,
       (SELECT count(*) FROM raw.order_items AS i WHERE i.order_id = o.order_id) AS lines,
       o.subtotal, o.discount_amount, o.total_amount,
       p.payment_status,
       to_char(d.delivered_ts AT TIME ZONE 'UTC'
               AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS delivered_sydney
FROM raw.orders AS o
JOIN raw.payments AS p USING (order_id)
JOIN raw.deliveries AS d USING (order_id)
WHERE o.order_number = 'SO-2025-0001029';
\else
\echo 'Volume 1 database not found. Skipped. You do not need it for this chapter.'
\endif
