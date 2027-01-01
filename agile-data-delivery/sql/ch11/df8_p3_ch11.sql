-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p3_ch11.sql: Chapter 11, Deliver a data migration or platform upgrade in working increments
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p3_ch11.sql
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

\echo '== Q2. What did loading history cost before? Finished before 29 August'
SELECT count(*)                                                      AS cards,
       min(hours)                                                    AS smallest,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY hours)::numeric, 2) AS middle,
       max(hours)                                                    AS largest
FROM (
    SELECT t.ticket_id, sum(e.hours) AS hours
    FROM worklog.wl_tickets AS t
    JOIN worklog.wl_time_entries AS e USING (ticket_id)
    WHERE t.work_type = 'migration'
      AND t.outcome_status = 'done'
      AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date < DATE '2025-08-29'
    GROUP BY t.ticket_id
) AS d;

\echo '== Q3. Check 1 and 2: counts and totals. The sales are invented. Times are Sydney time'
WITH old_side (sale_id, store, sold_at, amount) AS (
    VALUES ('S-01', 'Parramatta', TIMESTAMP '2024-06-28 10:15', 40.00),
           ('S-02', 'Melbourne',  TIMESTAMP '2024-06-29 13:30', 60.00),
           ('S-03', 'Melbourne',  TIMESTAMP '2024-06-30 14:05', 25.00),
           ('S-04', 'Parramatta', TIMESTAMP '2024-06-30 16:40', 80.00),
           ('S-05', 'Melbourne',  TIMESTAMP '2024-07-01 08:30', 35.00),
           ('S-06', 'Parramatta', TIMESTAMP '2024-07-01 09:10', 90.00),
           ('S-07', 'Melbourne',  TIMESTAMP '2024-07-01 12:00', 50.00),
           ('S-08', 'Parramatta', TIMESTAMP '2024-07-02 11:20', 20.00)
), new_side AS (
    SELECT * FROM old_side WHERE sale_id <> 'S-03'
    UNION ALL
    SELECT 'T-01', 'Melbourne', TIMESTAMP '2024-07-02 15:00', 25.00
)
SELECT (SELECT count(*)    FROM old_side) AS old_rows,
       (SELECT count(*)    FROM new_side) AS new_rows,
       (SELECT sum(amount) FROM old_side) AS old_total,
       (SELECT sum(amount) FROM new_side) AS new_total;

\echo '== Q4. Check 3: match row by row'
WITH old_side (sale_id, store, sold_at, amount) AS (
    VALUES ('S-01', 'Parramatta', TIMESTAMP '2024-06-28 10:15', 40.00),
           ('S-02', 'Melbourne',  TIMESTAMP '2024-06-29 13:30', 60.00),
           ('S-03', 'Melbourne',  TIMESTAMP '2024-06-30 14:05', 25.00),
           ('S-04', 'Parramatta', TIMESTAMP '2024-06-30 16:40', 80.00),
           ('S-05', 'Melbourne',  TIMESTAMP '2024-07-01 08:30', 35.00),
           ('S-06', 'Parramatta', TIMESTAMP '2024-07-01 09:10', 90.00),
           ('S-07', 'Melbourne',  TIMESTAMP '2024-07-01 12:00', 50.00),
           ('S-08', 'Parramatta', TIMESTAMP '2024-07-02 11:20', 20.00)
), new_side AS (
    SELECT * FROM old_side WHERE sale_id <> 'S-03'
    UNION ALL
    SELECT 'T-01', 'Melbourne', TIMESTAMP '2024-07-02 15:00', 25.00
)
SELECT coalesce(o.sale_id, n.sale_id)                    AS sale_id,
       coalesce(o.store, n.store)                        AS store,
       o.amount                                          AS old_amount,
       n.amount                                          AS new_amount,
       CASE WHEN n.sale_id IS NULL THEN 'missing from new'
            WHEN o.sale_id IS NULL THEN 'only in new'
            ELSE 'amounts differ' END                    AS problem
FROM old_side AS o
FULL JOIN new_side AS n USING (sale_id)
WHERE o.sale_id IS NULL
   OR n.sale_id IS NULL
   OR o.amount <> n.amount
ORDER BY sale_id;

\echo '== Q5. Check 4: totals by month, when the new platform dates sales in UTC'
WITH old_side (sale_id, store, sold_at, amount) AS (
    VALUES ('S-01', 'Parramatta', TIMESTAMP '2024-06-28 10:15', 40.00),
           ('S-02', 'Melbourne',  TIMESTAMP '2024-06-29 13:30', 60.00),
           ('S-03', 'Melbourne',  TIMESTAMP '2024-06-30 14:05', 25.00),
           ('S-04', 'Parramatta', TIMESTAMP '2024-06-30 16:40', 80.00),
           ('S-05', 'Melbourne',  TIMESTAMP '2024-07-01 08:30', 35.00),
           ('S-06', 'Parramatta', TIMESTAMP '2024-07-01 09:10', 90.00),
           ('S-07', 'Melbourne',  TIMESTAMP '2024-07-01 12:00', 50.00),
           ('S-08', 'Parramatta', TIMESTAMP '2024-07-02 11:20', 20.00)
), new_side AS (
    SELECT * FROM old_side WHERE sale_id <> 'S-03'
    UNION ALL
    SELECT 'T-01', 'Melbourne', TIMESTAMP '2024-07-02 15:00', 25.00
), new_utc AS (
    SELECT sale_id, amount,
           sold_at AT TIME ZONE 'Australia/Sydney' AT TIME ZONE 'UTC' AS sold_at
    FROM new_side
)
SELECT to_char(m.month, 'Mon YYYY')                                                 AS month,
       (SELECT sum(amount) FROM old_side WHERE date_trunc('month', sold_at) = m.month) AS old_total,
       (SELECT sum(amount) FROM new_utc  WHERE date_trunc('month', sold_at) = m.month) AS new_total_utc_dates,
       (SELECT sum(amount) FROM new_side WHERE date_trunc('month', sold_at) = m.month) AS new_total_sydney_dates
FROM (VALUES (TIMESTAMP '2024-06-01'), (TIMESTAMP '2024-07-01')) AS m (month)
ORDER BY m.month;

\echo '== Q6. What happened: loaded, released, tested'
SELECT t.sprint_id                                                              AS sprint,
       to_char(max(t.closed_at) FILTER (WHERE t.title LIKE 'Load history%')
               AT TIME ZONE 'Australia/Sydney', 'DD Mon')                       AS history_loaded,
       to_char(max(t.closed_at) FILTER (WHERE t.work_type = 'release')
               AT TIME ZONE 'Australia/Sydney', 'DD Mon')                       AS released,
       to_char(max(t.closed_at) FILTER (WHERE t.title LIKE 'Add reconciliation tests%')
               AT TIME ZONE 'Australia/Sydney', 'DD Mon')                       AS tests_finished,
       (max(t.closed_at) FILTER (WHERE t.title LIKE 'Add reconciliation tests%')
               AT TIME ZONE 'Australia/Sydney')::date
       - (max(t.closed_at) FILTER (WHERE t.work_type = 'release')
               AT TIME ZONE 'Australia/Sydney')::date                           AS days_after_release
FROM worklog.wl_tickets AS t
WHERE t.sprint_id IN (18, 19)
GROUP BY t.sprint_id
ORDER BY t.sprint_id;

\echo '== Q7. What was still open from the first half when the second half began?'
SELECT t.ticket_id,
       t.title,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS closed
FROM worklog.wl_tickets AS t
WHERE t.sprint_id = 18
  AND t.closed_at >= TIMESTAMP '2025-09-15 09:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.closed_at;

\echo '== Q8. When did the second half start loading?'
SELECT t.ticket_id,
       to_char(t.started_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI') AS second_load_started,
       (SELECT to_char(p.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI')
        FROM worklog.wl_tickets AS p
        WHERE p.sprint_id = 18
          AND p.title LIKE 'Add reconciliation tests%')                         AS first_tests_finished
FROM worklog.wl_tickets AS t
WHERE t.sprint_id = 19
  AND t.title LIKE 'Load history%';

\echo '== Q9. Hours and results for the two halves'
SELECT s.sprint_id                                                        AS sprint,
       s.planned_items                                                    AS planned,
       s.completed_items                                                  AS finished_in_sprint,
       (SELECT sum(e.hours)
        FROM worklog.wl_time_entries AS e
        JOIN worklog.wl_tickets AS t USING (ticket_id)
        WHERE t.sprint_id = s.sprint_id)                                  AS hours_on_its_cards,
       (SELECT sum(e.hours)
        FROM worklog.wl_time_entries AS e
        JOIN worklog.wl_tickets AS t USING (ticket_id)
        WHERE t.sprint_id = s.sprint_id
          AND t.title LIKE 'Add reconciliation tests%')                   AS hours_on_tests
FROM worklog.wl_sprints AS s
WHERE s.sprint_id IN (18, 19)
ORDER BY s.sprint_id;

\echo '== Q9, part 2. Hours spent during Sprint 19 on cards from Sprint 18'
SELECT sum(e.hours) AS carried_hours
FROM worklog.wl_time_entries AS e
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id = 18
  AND e.work_date BETWEEN DATE '2025-09-15' AND DATE '2025-09-28';

\echo '== Check for DF8-11-A. The same dates for the first migration, Sprint 9'
SELECT t.sprint_id                                                              AS sprint,
       to_char(max(t.closed_at) FILTER (WHERE t.title LIKE 'Load history%')
               AT TIME ZONE 'Australia/Sydney', 'DD Mon')                       AS history_loaded,
       to_char(max(t.closed_at) FILTER (WHERE t.work_type = 'release')
               AT TIME ZONE 'Australia/Sydney', 'DD Mon')                       AS released,
       to_char(max(t.closed_at) FILTER (WHERE t.title LIKE 'Add reconciliation tests%')
               AT TIME ZONE 'Australia/Sydney', 'DD Mon')                       AS tests_finished,
       (max(t.closed_at) FILTER (WHERE t.title LIKE 'Add reconciliation tests%')
               AT TIME ZONE 'Australia/Sydney')::date
       - (max(t.closed_at) FILTER (WHERE t.work_type = 'release')
               AT TIME ZONE 'Australia/Sydney')::date                           AS days_after_release
FROM worklog.wl_tickets AS t
WHERE t.sprint_id = 9
GROUP BY t.sprint_id
ORDER BY t.sprint_id;

\echo '== Check for DF8-11-A. What was still open from Sprint 9 when Sprint 10 began?'
SELECT t.ticket_id,
       t.title,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS closed
FROM worklog.wl_tickets AS t
WHERE t.sprint_id = 9
  AND t.closed_at >= TIMESTAMP '2025-05-12 09:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.closed_at;
