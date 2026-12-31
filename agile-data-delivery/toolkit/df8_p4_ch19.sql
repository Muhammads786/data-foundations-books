-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p4_ch19.sql: Chapter 19, Retire a report, feed, or table safely without breaking downstream trust
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p4_ch19.sql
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

\echo '== Q2. What happened when SBT retired a report before'
SELECT t.ticket_id,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')  AS asked,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')   AS closed,
       t.outcome_status                                         AS outcome,
       round(extract(epoch FROM t.closed_at - t.created_at) / 86400, 1) AS days,
       (SELECT sum(e.hours) FROM worklog.wl_time_entries AS e WHERE e.ticket_id = t.ticket_id) AS hours,
       coalesce(b.owner_team, 'Nobody')                         AS stopped_by
FROM worklog.wl_tickets AS t
LEFT JOIN worklog.wl_blockers AS b USING (ticket_id)
WHERE t.title = 'Retire an unused report'
  AND t.created_at < TIMESTAMP '2025-11-27 09:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.created_at;

\echo '== Q3. A practice list of readers. These rows are INVENTED for this lab and are not in the work log'
WITH readers (reader, owner_team, reads_it, last_read) AS (
    VALUES ('Overnight delivery job',     'Data team',        'Daily',      DATE '2025-11-26'),
           ('Unknown service account',    'Nobody yet',       'Daily',      DATE '2025-11-26'),
           ('Supplier scorecard',         'Trading',          'Weekly',     DATE '2025-11-24'),
           ('Month-end accruals sheet',   'Finance',          'Monthly',    DATE '2025-10-31'),
           ('Stocktake check',            'Store Operations', 'Quarterly',  DATE '2025-09-30'),
           ('Year-end audit pack',        'Finance',          'Yearly',     DATE '2025-07-08'),
           ('Old test query',             'Data team',        'Once',       DATE '2025-03-12')
)
SELECT reader, owner_team, reads_it,
       to_char(last_read, 'DD Mon')            AS last_read,
       DATE '2025-11-27' - last_read           AS days_ago,
       CASE WHEN DATE '2025-11-27' - last_read <= 30 THEN 'Yes' ELSE 'No' END AS seen_in_30_days,
       CASE WHEN DATE '2025-11-27' - last_read <= 90 THEN 'Yes' ELSE 'No' END AS seen_in_90_days
FROM readers
ORDER BY days_ago, reader;

\echo '== Q4. How long do you need to look? The same invented list'
WITH readers (reader, last_read) AS (
    VALUES ('Overnight delivery job', DATE '2025-11-26'), ('Unknown service account', DATE '2025-11-26'),
           ('Supplier scorecard', DATE '2025-11-24'), ('Month-end accruals sheet', DATE '2025-10-31'),
           ('Stocktake check', DATE '2025-09-30'), ('Year-end audit pack', DATE '2025-07-08'),
           ('Old test query', DATE '2025-03-12')
)
SELECT v.days_back,
       count(*) FILTER (WHERE DATE '2025-11-27' - r.last_read <= v.days_back) AS readers_found,
       count(*)                                                               AS readers_in_all
FROM readers AS r CROSS JOIN (VALUES (7), (30), (90), (396)) AS v(days_back)
GROUP BY v.days_back
ORDER BY v.days_back;

\echo '== Q5. Deleting expired customer extracts: how often, and for how long?'
SELECT count(*)                                                 AS tickets,
       sum((SELECT sum(e.hours) FROM worklog.wl_time_entries AS e WHERE e.ticket_id = t.ticket_id)) AS hours,
       to_char(min(t.created_at) AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS first_asked,
       to_char(max(t.created_at) AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS last_asked
FROM worklog.wl_tickets AS t
WHERE t.title = 'Delete expired customer extracts'
  AND t.created_at < TIMESTAMP '2025-11-27 09:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Q6. How Sprint 24, retention rules for retired feeds, ended'
SELECT s.planned_items, s.completed_items,
       (SELECT to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon HH24:MI')
        FROM worklog.wl_tickets AS t WHERE t.sprint_id = 24 AND t.work_type = 'release') AS first_release,
       (SELECT to_char(max(t.closed_at) AT TIME ZONE 'Australia/Sydney', 'Dy DD Mon HH24:MI')
        FROM worklog.wl_tickets AS t WHERE t.sprint_id = 24)                              AS last_card_closed
FROM worklog.wl_sprints AS s
WHERE s.sprint_id = 24;

\echo '== Q7. The deletion that was still open at the end of the year'
SELECT t.ticket_id, t.title, t.class_of_service,
       to_char(t.created_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')  AS asked,
       to_char(t.started_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')  AS started,
       t.outcome_status                                         AS state,
       (SELECT sum(e.hours) FROM worklog.wl_time_entries AS e WHERE e.ticket_id = t.ticket_id) AS hours_so_far
FROM worklog.wl_tickets AS t
WHERE t.work_type = 'retirement'
  AND t.created_at >= TIMESTAMP '2025-11-27 09:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Check for DF8-19-A. How much of each retirement was waiting on a stop?'
SELECT t.ticket_id, b.owner_team, b.blocker_type,
       round(extract(epoch FROM b.resolved_at - b.opened_at) / 86400, 1)  AS days_stopped,
       round(extract(epoch FROM t.closed_at - t.created_at) / 86400, 1)   AS days_in_all,
       round(100 * extract(epoch FROM b.resolved_at - b.opened_at)
                 / extract(epoch FROM t.closed_at - t.created_at))        AS stopped_pct
FROM worklog.wl_tickets AS t
JOIN worklog.wl_blockers AS b USING (ticket_id)
WHERE t.title = 'Retire an unused report'
ORDER BY t.created_at;
