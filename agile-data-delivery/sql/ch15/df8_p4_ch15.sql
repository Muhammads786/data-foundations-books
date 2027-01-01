-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p4_ch15.sql: Chapter 15, Set WIP limits and classes of service when urgent asks collide
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p4_ch15.sql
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

\echo '== Q2. One person''s open work at 09:00 on Monday 3 November'
SELECT t.ticket_id,
       t.title,
       t.lane,
       t.class_of_service,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon') AS asked,
       s.to_status                                                 AS state
FROM worklog.wl_tickets AS t
JOIN worklog.wl_team_members AS m ON m.member_id = t.owner_id
CROSS JOIN LATERAL (
    SELECT e.to_status
    FROM worklog.wl_status_events AS e
    WHERE e.ticket_id = t.ticket_id
      AND e.changed_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
    ORDER BY e.changed_at DESC, e.event_id DESC
    LIMIT 1) AS s
WHERE m.role = 'BI Analyst'
  AND s.to_status NOT IN ('done', 'cancelled')
ORDER BY t.created_at;

\echo '== Q3. The four classes in the run lane: asks so far, and days from asked to finished'
SELECT t.class_of_service,
       count(*)                                                          AS finished,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM t.closed_at - t.created_at)))::numeric / 86400, 1) AS middle_days,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1)                AS pct_of_tickets
FROM worklog.wl_tickets AS t
WHERE t.lane = 'run'
  AND t.outcome_status = 'done'
  AND t.closed_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY t.class_of_service
ORDER BY middle_days;

\echo '== Q4. How often did an expedite ticket arrive while another was open?'
WITH arrivals AS (
    SELECT a.ticket_id,
           (SELECT count(*)
            FROM worklog.wl_tickets AS o
            WHERE o.class_of_service = 'expedite'
              AND o.ticket_id <> a.ticket_id
              AND o.created_at <= a.created_at
              AND o.closed_at  >  a.created_at) AS already_open
    FROM worklog.wl_tickets AS a
    WHERE a.class_of_service = 'expedite'
      AND a.created_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
)
SELECT count(*)                                        AS expedite_tickets,
       count(*) FILTER (WHERE already_open > 0)        AS met_another,
       string_agg(ticket_id, ', ' ORDER BY ticket_id)
           FILTER (WHERE already_open > 0)             AS which
FROM arrivals;

\echo '== Q4, part 2. The eight that met another'
SELECT t.ticket_id,
       t.title,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')  AS asked,
       t.sbt_event_ref                                           AS event
FROM worklog.wl_tickets AS t
WHERE t.class_of_service = 'expedite'
  AND t.created_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
  AND EXISTS (SELECT 1
              FROM worklog.wl_tickets AS o
              WHERE o.class_of_service = 'expedite'
                AND o.ticket_id <> t.ticket_id
                AND o.created_at <= t.created_at
                AND o.closed_at  >  t.created_at)
ORDER BY t.created_at;

\echo '== Q5. When more is open, does each ticket take longer? Standard run-lane tickets'
WITH started AS (
    SELECT extract(epoch FROM t.closed_at - t.started_at) / 86400 AS days,
           (SELECT count(*)
            FROM worklog.wl_tickets AS o
            WHERE o.lane = 'run'
              AND o.ticket_id <> t.ticket_id
              AND o.started_at <= t.started_at
              AND o.closed_at  >  t.started_at)                   AS others_open
    FROM worklog.wl_tickets AS t
    WHERE t.lane = 'run'
      AND t.class_of_service = 'standard'
      AND t.outcome_status = 'done'
      AND t.closed_at < TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
)
SELECT CASE WHEN others_open <= 3 THEN '0 to 3 others open'
            ELSE '4 or more others open' END                       AS when_it_started,
       count(*)                                                    AS tickets,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY days))::numeric, 1)  AS middle_days,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY days))::numeric, 1) AS days_for_85_pct
FROM started
GROUP BY 1
ORDER BY 1;

\echo '== Q6. How many run-lane tickets are in progress at 10:00 on a working day? To 31 October'
WITH days AS (
    SELECT DISTINCT work_date
    FROM worklog.wl_time_entries
    WHERE work_date <= DATE '2025-10-31'
      AND extract(isodow FROM work_date) < 6
), wip AS (
    SELECT d.work_date,
           (SELECT count(*)
            FROM worklog.wl_tickets AS t
            WHERE t.lane = 'run'
              AND t.started_at <= (d.work_date + TIME '10:00') AT TIME ZONE 'Australia/Sydney'
              AND t.closed_at  >  (d.work_date + TIME '10:00') AT TIME ZONE 'Australia/Sydney') AS open_tickets
    FROM days AS d
)
SELECT count(*)                                                        AS working_days,
       round(avg(open_tickets), 1)                                     AS average_open,
       max(open_tickets)                                               AS most_open,
       count(*) FILTER (WHERE open_tickets <= 3)                       AS days_at_3_or_fewer,
       count(*) FILTER (WHERE open_tickets <= 4)                       AS days_at_4_or_fewer,
       count(*) FILTER (WHERE open_tickets <= 5)                       AS days_at_5_or_fewer
FROM wip;

\echo '== Q7. How many run-lane tickets were in progress just before 09:00 on 3 November?'
SELECT count(*)                                                        AS in_progress_or_stopped,
       string_agg(t.ticket_id, ', ' ORDER BY t.ticket_id)              AS which
FROM worklog.wl_tickets AS t
WHERE t.lane = 'run'
  AND t.started_at <  TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney'
  AND t.closed_at  >= TIMESTAMP '2025-11-03 09:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Q8. What happened to the four run-lane tickets, and who did the work?'
SELECT t.ticket_id,
       t.class_of_service,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')       AS closed,
       (SELECT string_agg(w.role || ' ' || w.hours, ', ' ORDER BY w.hours DESC, w.role)
        FROM (SELECT m.role, sum(e.hours) AS hours
              FROM worklog.wl_time_entries AS e
              JOIN worklog.wl_team_members AS m USING (member_id)
              WHERE e.ticket_id = t.ticket_id
                AND e.work_date >= DATE '2025-11-03'
              GROUP BY m.role) AS w)                                     AS hours_from_3_november
FROM worklog.wl_tickets AS t
WHERE t.ticket_id IN ('DT-0556', 'DT-0557', 'DT-0558', 'DT-0568')
ORDER BY t.closed_at;

\echo '== Q9. Why was the month-end extract stopped?'
SELECT b.ticket_id, b.blocker_type, b.owner_team,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon HH24:MI')    AS stopped,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon HH24:MI')  AS cleared
FROM worklog.wl_blockers AS b
WHERE b.ticket_id = 'DT-0558';

\echo '== Check for DF8-15-A. The same count for each owner, to 31 October'
WITH days AS (
    SELECT DISTINCT work_date
    FROM worklog.wl_time_entries
    WHERE work_date <= DATE '2025-10-31'
      AND extract(isodow FROM work_date) < 6
), wip AS (
    SELECT m.role,
           (SELECT count(*)
            FROM worklog.wl_tickets AS t
            WHERE t.owner_id = m.member_id
              AND t.started_at <= (d.work_date + TIME '10:00') AT TIME ZONE 'Australia/Sydney'
              AND t.closed_at  >  (d.work_date + TIME '10:00') AT TIME ZONE 'Australia/Sydney') AS open_tickets
    FROM days AS d
    CROSS JOIN worklog.wl_team_members AS m
)
SELECT role,
       round(avg(open_tickets), 1)                      AS average_open,
       max(open_tickets)                                AS most_open,
       count(*) FILTER (WHERE open_tickets > 2)         AS days_over_2,
       count(*) FILTER (WHERE open_tickets > 3)         AS days_over_3
FROM wip
GROUP BY role
ORDER BY days_over_2 DESC, role;
