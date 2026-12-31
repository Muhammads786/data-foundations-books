-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p2_ch07.sql: Chapter 7, Write a Definition of Done that protects production
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p2_ch07.sql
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

\echo '== Q2. Which Sprint 8 cards were finished when the table was released?'
SELECT t.ticket_id,
       t.title,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS closed,
       CASE WHEN t.work_type = 'release'     THEN 'Release'
            WHEN t.closed_at <= r.closed_at  THEN 'Before'
            ELSE 'After' END                                                  AS against_release
FROM worklog.wl_tickets AS t
JOIN worklog.wl_tickets AS r
  ON r.sprint_id = t.sprint_id AND r.work_type = 'release'
WHERE t.sprint_id = 8
ORDER BY t.closed_at;

\echo '== Q3. All 24 releases: which kinds of card finished after the release?'
SELECT regexp_replace(t.title, ' for .*$', '')               AS kind_of_card,
       count(*)                                              AS cards_done,
       count(*) FILTER (WHERE t.closed_at > r.closed_at)     AS after_release
FROM worklog.wl_tickets AS t
JOIN worklog.wl_tickets AS r
  ON r.sprint_id = t.sprint_id AND r.work_type = 'release'
WHERE t.work_type <> 'release'
  AND t.outcome_status = 'done'
GROUP BY 1
ORDER BY after_release DESC, kind_of_card;

\echo '== Q4. The releases that went out before their masking rules'
SELECT t.sprint_id AS sprint,
       r.title     AS release,
       to_char(r.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS released,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS rules_done,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
     - (r.closed_at AT TIME ZONE 'Australia/Sydney')::date                    AS days_between
FROM worklog.wl_tickets AS t
JOIN worklog.wl_tickets AS r
  ON r.sprint_id = t.sprint_id AND r.work_type = 'release'
WHERE t.title LIKE 'Set retention and masking rules%'
  AND t.closed_at > r.closed_at
ORDER BY t.sprint_id;

\echo '== Q5. A masking check you can run (four invented customers)'
WITH served (customer_id, phone, email) AS (
    VALUES ('C-1', '****006',      'a***@example.com'),
           ('C-2', '0491 570 156', 'b***@example.com'),
           ('C-3', '****157',      'casey@example.com'),
           ('C-4', NULL,           NULL)
)
SELECT count(*)                                                  AS rows_checked,
       count(*) FILTER (WHERE phone !~ '^\*{4}[0-9]{3}$')         AS readable_phones,
       count(*) FILTER (WHERE email !~ '^.\*{3}@')               AS readable_emails
FROM served;

\echo '== Q6. The query an assistant might write: hours and status changes for Sprint 8'
SELECT t.sprint_id           AS sprint,
       sum(e.hours)          AS hours,
       count(s.event_id)     AS status_changes
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
JOIN worklog.wl_status_events AS s USING (ticket_id)
WHERE t.sprint_id = 8
GROUP BY t.sprint_id;

\echo '== Q7. The same question, counted separately and then joined'
WITH time_spent AS (
    SELECT ticket_id, sum(hours) AS hours
    FROM worklog.wl_time_entries
    GROUP BY ticket_id
), changes AS (
    SELECT ticket_id, count(*) AS status_changes
    FROM worklog.wl_status_events
    GROUP BY ticket_id
)
SELECT t.sprint_id           AS sprint,
       sum(h.hours)          AS hours,
       sum(c.status_changes) AS status_changes
FROM worklog.wl_tickets AS t
LEFT JOIN time_spent AS h USING (ticket_id)
LEFT JOIN changes AS c USING (ticket_id)
WHERE t.sprint_id = 8
GROUP BY t.sprint_id;

\echo '== Q8. One control total that catches the error'
SELECT sum(e.hours) AS hours_from_time_entries
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id = 8;

\echo '== Q9. After the February checkout release: repairing code and repairing data'
SELECT t.ticket_id,
       t.title,
       t.work_type,
       sum(e.hours) AS hours
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.sbt_event_ref = 'checkout_release'
  AND t.work_type IN ('data_fix', 'backfill', 'reconciliation')
GROUP BY t.ticket_id
ORDER BY t.ticket_id;

\echo '== Check for DF8-07-A. Reconciliation tests that finished after the release'
SELECT t.sprint_id AS sprint,
       r.title     AS release,
       (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
     - (r.closed_at AT TIME ZONE 'Australia/Sydney')::date AS days_after
FROM worklog.wl_tickets AS t
JOIN worklog.wl_tickets AS r
  ON r.sprint_id = t.sprint_id AND r.work_type = 'release'
WHERE t.title LIKE 'Add reconciliation tests%'
  AND t.outcome_status = 'done'
  AND t.closed_at > r.closed_at
ORDER BY days_after DESC, t.sprint_id;

\echo '== Check for DF8-07-C. The query to review'
SELECT count(*)               AS tickets,
       round(avg(e.hours), 2) AS avg_hours
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.lane = 'run'
  AND (t.closed_at AT TIME ZONE 'UTC')::date
      BETWEEN DATE '2025-04-01' AND DATE '2025-04-30';

\echo '== Check for DF8-07-C. The corrected query'
WITH finished AS (
    SELECT t.ticket_id, COALESCE(sum(e.hours), 0) AS hours
    FROM worklog.wl_tickets AS t
    LEFT JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.lane = 'run'
      AND t.outcome_status = 'done'
      AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
          BETWEEN DATE '2025-04-01' AND DATE '2025-04-30'
    GROUP BY t.ticket_id
)
SELECT count(*) AS tickets, round(avg(hours), 2) AS avg_hours
FROM finished;

\echo '== Check for DF8-07-C. What the UTC date and the cancelled tickets change'
SELECT count(*) FILTER (WHERE (closed_at AT TIME ZONE 'Australia/Sydney')::date
                        BETWEEN DATE '2025-04-01' AND DATE '2025-04-30') AS closed_sydney,
       count(*) FILTER (WHERE (closed_at AT TIME ZONE 'UTC')::date
                        BETWEEN DATE '2025-04-01' AND DATE '2025-04-30') AS closed_utc,
       count(*) FILTER (WHERE outcome_status = 'cancelled'
                          AND (closed_at AT TIME ZONE 'Australia/Sydney')::date
                        BETWEEN DATE '2025-04-01' AND DATE '2025-04-30') AS cancelled
FROM worklog.wl_tickets
WHERE lane = 'run';
