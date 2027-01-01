-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p3_ch13.sql: Chapter 13, Review working data with stakeholders and reset expectations cleanly
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p3_ch13.sql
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

\echo '== Q2. What can you show at 16:00 on 4 July? The state of all 11 cards'
SELECT CASE s.to_status WHEN 'done' THEN '1 Done'
                        WHEN 'in_progress' THEN '2 In progress'
                        WHEN 'blocked' THEN '3 Stopped' ELSE s.to_status END      AS state,
       split_part(t.title, ' for order', 1)                                     AS card,
       to_char(s.changed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')  AS since
FROM worklog.wl_tickets AS t
CROSS JOIN LATERAL (
    SELECT e.to_status, e.changed_at
    FROM worklog.wl_status_events AS e
    WHERE e.ticket_id = t.ticket_id
      AND e.changed_at <= TIMESTAMP '2025-07-04 16:00' AT TIME ZONE 'Australia/Sydney'
    ORDER BY e.changed_at DESC, e.event_id DESC
    LIMIT 1) AS s
WHERE t.sprint_id = 13
ORDER BY state, s.changed_at;

\echo '== Q3. The demonstration: did the average order go up? (six invented online orders)'
WITH orders (month, goods, delivery) AS (
    VALUES ('1 June', 72.00, 9.95), ('1 June', 64.00, 9.95), ('1 June', 74.00, 9.95),
           ('2 July', 74.00, 9.95), ('2 July', 58.00, 9.95), ('2 July', 66.00, 9.95)
)
SELECT month,
       round(avg(CASE WHEN month = '2 July' THEN goods + delivery
                      ELSE goods END), 2)                       AS total_amount_field,
       round(avg(goods), 2)                                     AS goods_value,
       round(avg(goods + delivery), 2)                          AS charged_amount
FROM orders
GROUP BY month
ORDER BY month;

\echo '== Q4. The same six orders, as a percentage change from June to July'
WITH orders (month, goods, delivery) AS (
    VALUES ('1 June', 72.00, 9.95), ('1 June', 64.00, 9.95), ('1 June', 74.00, 9.95),
           ('2 July', 74.00, 9.95), ('2 July', 58.00, 9.95), ('2 July', 66.00, 9.95)
), m AS (
    SELECT avg(goods) FILTER (WHERE month = '1 June')            AS goods_june,
           avg(goods) FILTER (WHERE month = '2 July')            AS goods_july,
           avg(goods + delivery) FILTER (WHERE month = '1 June') AS charged_june,
           avg(goods + delivery) FILTER (WHERE month = '2 July') AS charged_july
    FROM orders
)
SELECT round(100 * (charged_july / goods_june - 1), 1)   AS total_amount_field_pct,
       round(100 * (goods_july / goods_june - 1), 1)     AS goods_value_pct,
       round(100 * (charged_july / charged_june - 1), 1) AS charged_amount_pct
FROM m;

\echo '== Q5. How long does Finance usually take to settle a question? Cleared before the review'
SELECT count(*)                                                               AS questions,
       round(min(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400, 1) AS shortest_days,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM b.resolved_at - b.opened_at)))::numeric / 86400, 1) AS middle_days,
       round(max(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400, 1) AS longest_days,
       count(*) FILTER (WHERE extract(epoch FROM b.resolved_at - b.opened_at) / 86400 > 3.2) AS longer_than_3_2_days,
       string_agg(round(extract(epoch FROM b.resolved_at - b.opened_at) / 86400, 1)::text, ' and ' ORDER BY b.resolved_at - b.opened_at)
           FILTER (WHERE extract(epoch FROM b.resolved_at - b.opened_at) / 86400 > 3.2) AS those_took
FROM worklog.wl_blockers AS b
WHERE b.blocker_type = 'unclear_requirement'
  AND b.owner_team = 'Finance'
  AND b.resolved_at < TIMESTAMP '2025-07-04 16:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Q6. How long has the release waited so far, and when would the longest wait end?'
SELECT b.ticket_id,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')          AS asked,
       round(extract(epoch FROM TIMESTAMP '2025-07-04 16:00' AT TIME ZONE 'Australia/Sydney'
                              - b.opened_at) / 86400, 1)                              AS days_so_far,
       to_char((b.opened_at AT TIME ZONE 'Australia/Sydney') + INTERVAL '8 days', 'DD Mon') AS after_eight_days
FROM worklog.wl_blockers AS b
WHERE b.ticket_id = 'DT-0318';

\echo '== Q7. What happened after the review?'
SELECT t.ticket_id,
       t.title,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS asked,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')  AS closed
FROM worklog.wl_tickets AS t
WHERE (t.sprint_id = 13 OR t.sbt_event_ref = 'order_total_change')
  AND t.closed_at > TIMESTAMP '2025-07-04 16:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.closed_at;

\echo '== Q8. When did Finance settle the question?'
SELECT b.ticket_id,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')       AS settled,
       round(extract(epoch FROM b.resolved_at - b.opened_at) / 86400, 1)             AS days_waited
FROM worklog.wl_blockers AS b
WHERE b.ticket_id IN ('DT-0318', 'DT-0312', 'DT-0357')
  AND b.owner_team = 'Finance'
ORDER BY b.resolved_at;

\echo '== Check for DF8-13-A. Sprints 1 to 12: finished on time, and how late were the rest?'
WITH cards AS (
    SELECT t.outcome_status,
           (t.closed_at AT TIME ZONE 'Australia/Sydney')::date - s.end_date AS days_after
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_sprints AS s USING (sprint_id)
    WHERE t.sprint_id <= 12
)
SELECT count(*)                                                                    AS planned,
       count(*) FILTER (WHERE outcome_status = 'done' AND days_after <= 0)          AS on_time,
       round(100.0 * count(*) FILTER (WHERE outcome_status = 'done' AND days_after <= 0) / count(*), 1) AS on_time_pct,
       count(*) FILTER (WHERE outcome_status = 'done' AND days_after > 0)           AS finished_later,
       count(*) FILTER (WHERE outcome_status = 'cancelled')                        AS cancelled,
       percentile_disc(0.5) WITHIN GROUP (ORDER BY days_after)
           FILTER (WHERE outcome_status = 'done' AND days_after > 0)                AS middle_days_late,
       count(*) FILTER (WHERE outcome_status = 'done' AND days_after BETWEEN 1 AND 7) AS within_a_week,
       max(days_after) FILTER (WHERE outcome_status = 'done')                       AS longest_days_late
FROM cards;
