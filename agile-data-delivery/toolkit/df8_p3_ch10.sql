-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p3_ch10.sql: Chapter 10, Plan a data sprint around dependencies, not wishful thinking
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p3_ch10.sql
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

\echo '== Q2. How many planned cards had stopped in Sprints 1 to 5, by 09:00 on 14 March?'
SELECT count(DISTINCT t.ticket_id)                                       AS planned_cards,
       count(DISTINCT b.ticket_id)                                       AS stopped,
       count(DISTINCT b.ticket_id) FILTER (WHERE b.owner_team <> 'Data Team') AS waiting_for_others
FROM worklog.wl_tickets AS t
LEFT JOIN worklog.wl_blockers AS b
  ON b.ticket_id = t.ticket_id
 AND b.opened_at < TIMESTAMP '2025-03-14 09:00' AT TIME ZONE 'Australia/Sydney'
WHERE t.sprint_id <= 5;

\echo '== Q3. How long do other teams take to clear a wait? Both lanes, cleared by 09:00 on 14 March'
SELECT b.owner_team                                                      AS who_we_wait_for,
       count(*)                                                          AS waits,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM b.resolved_at - b.opened_at)))::numeric / 86400, 1) AS middle_days,
       round(max(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400, 1)              AS longest_days
FROM worklog.wl_blockers AS b
WHERE b.owner_team <> 'Data Team'
  AND b.resolved_at < TIMESTAMP '2025-03-14 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY b.owner_team
ORDER BY longest_days DESC, who_we_wait_for;

\echo '== Q4. How long does each kind of card take, from start to finish? Sprints 1 to 5'
SELECT split_part(t.title, ' for ', 1)                                   AS card,
       count(*)                                                          AS finished,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM t.closed_at - t.started_at)))::numeric / 86400, 1) AS middle_days
FROM worklog.wl_tickets AS t
WHERE t.sprint_id <= 5
  AND t.outcome_status = 'done'
  AND t.work_type <> 'release'
  AND t.closed_at < TIMESTAMP '2025-03-14 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY 1
ORDER BY middle_days, card;

\echo '== Q4, part 2. The longest chain, one card after another'
WITH typical AS (
    SELECT split_part(t.title, ' for ', 1) AS card,
           round((percentile_cont(0.5) WITHIN GROUP (
               ORDER BY extract(epoch FROM t.closed_at - t.started_at)))::numeric / 86400, 1) AS middle_days
    FROM worklog.wl_tickets AS t
    WHERE t.sprint_id <= 5
      AND t.outcome_status = 'done'
      AND t.work_type <> 'release'
      AND t.closed_at < TIMESTAMP '2025-03-14 09:00' AT TIME ZONE 'Australia/Sydney'
    GROUP BY 1
), chain (step, card) AS (
    VALUES (1, 'Profile the source'), (2, 'Agree field definitions'),
           (3, 'Build the capture job'), (4, 'Build the core table'),
           (5, 'Add reconciliation tests')
)
SELECT c.step, c.card, y.middle_days,
       sum(y.middle_days) OVER (ORDER BY c.step) AS running_total
FROM chain AS c
JOIN typical AS y USING (card)
ORDER BY c.step;

\echo '== Q5. In Sprints 1 to 5, was the earlier step finished before the later one started?'
WITH steps AS (
    SELECT sprint_id,
           max(closed_at)  FILTER (WHERE title LIKE 'Profile the source%')      AS profiled,
           max(closed_at)  FILTER (WHERE title LIKE 'Agree field definitions%') AS defined,
           min(started_at) FILTER (WHERE title LIKE 'Build the capture job%')   AS capture_began,
           min(started_at) FILTER (WHERE title LIKE 'Build the core table%')    AS core_began
    FROM worklog.wl_tickets
    WHERE sprint_id <= 5
      AND outcome_status = 'done'
    GROUP BY sprint_id
)
SELECT count(*)                                              AS sprints,
       count(*) FILTER (WHERE profiled <= capture_began)     AS profiled_before_capture,
       count(*) FILTER (WHERE defined <= core_began)         AS defined_before_core_table
FROM steps;

\echo '== Q6. Who logged project hours in Sprint 6?'
SELECT m.role,
       coalesce(sum(e.hours) FILTER (WHERE e.lane = 'project'), 0) AS project_hours,
       coalesce(sum(e.hours), 0)                                   AS all_hours
FROM worklog.wl_team_members AS m
LEFT JOIN worklog.wl_time_entries AS e
  ON e.member_id = m.member_id
 AND e.work_date BETWEEN DATE '2025-03-17' AND DATE '2025-03-30'
GROUP BY m.member_id, m.role
ORDER BY m.member_id;

\echo '== Q7. What stopped in Sprint 6?'
SELECT t.ticket_id,
       split_part(t.title, ' for ', 1)                                         AS card,
       b.owner_team                                                            AS who_can_clear_it,
       to_char(t.started_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')           AS card_started,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')            AS stopped,
       to_char(b.resolved_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')          AS cleared,
       round(extract(epoch FROM b.resolved_at - b.opened_at) / 86400, 1)         AS days
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id = 6
ORDER BY b.opened_at;

\echo '== Q8. What if the same request had been made at 09:00 on 14 March?'
SELECT t.ticket_id,
       b.owner_team                                                            AS who_can_clear_it,
       to_char((TIMESTAMP '2025-03-14 09:00' AT TIME ZONE 'Australia/Sydney'
                + (b.resolved_at - b.opened_at)) AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS answer_by,
       to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')            AS card_really_stopped,
       TIMESTAMP '2025-03-14 09:00' AT TIME ZONE 'Australia/Sydney'
         + (b.resolved_at - b.opened_at) < b.opened_at                          AS before_it_was_needed
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id = 6
  AND b.owner_team <> 'Data Team'
ORDER BY b.opened_at;

\echo '== Q9. How did Sprint 6 end?'
SELECT s.planned_items AS planned,
       s.completed_items AS finished_in_sprint
FROM worklog.wl_sprints AS s
WHERE s.sprint_id = 6;

\echo '== Q9, part 2. When did the main cards close?'
SELECT t.ticket_id,
       t.title,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon') AS closed
FROM worklog.wl_tickets AS t
WHERE t.sprint_id = 6
  AND (t.work_type = 'release' OR t.title LIKE 'Build%' OR t.title LIKE 'Add recon%')
ORDER BY t.closed_at;

\echo '== Check for DF8-10-A. The same waits, two weeks later'
SELECT b.owner_team                                                      AS who_we_wait_for,
       count(*)                                                          AS waits,
       round((percentile_cont(0.5) WITHIN GROUP (
           ORDER BY extract(epoch FROM b.resolved_at - b.opened_at)))::numeric / 86400, 1) AS middle_days,
       round(max(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400, 1)              AS longest_days
FROM worklog.wl_blockers AS b
WHERE b.owner_team <> 'Data Team'
  AND b.resolved_at < TIMESTAMP '2025-03-28 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY b.owner_team
ORDER BY longest_days DESC, who_we_wait_for;

\echo '== Check for DF8-10-A. What stopped in Sprint 7?'
SELECT b.owner_team AS who_we_wait_for, count(*) AS cards
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.sprint_id = 7
GROUP BY b.owner_team
ORDER BY cards DESC, who_we_wait_for;
