-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_p4_ch14.sql: Chapter 14, Design a Kanban board that makes invisible operational work visible
-- Chapter file version: v0.1. Needs: SBT work log v1.0 (LOCKED).
-- Engine: PostgreSQL 14 or later. Read-only: this file changes no tables.
-- Before you start: load worklog_v1.0_schema.sql, then worklog_v1.0_seed.sql.
-- Run: psql -X -d sbt_worklog -f df8_p4_ch14.sql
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

\echo '== Q2. The run lane at 09:00 on Monday 13 October'
SELECT CASE s.to_status WHEN 'ready' THEN '1 Ready'
                        WHEN 'in_progress' THEN '2 Doing'
                        WHEN 'blocked' THEN '3 Stopped' END               AS state,
       t.ticket_id,
       t.title,
       t.class_of_service,
       m.role                                                            AS owner,
       round(extract(epoch FROM TIMESTAMP '2025-10-13 09:00' AT TIME ZONE 'Australia/Sydney'
                              - t.created_at) / 86400, 1)                AS days_since_asked
FROM worklog.wl_tickets AS t
JOIN worklog.wl_team_members AS m ON m.member_id = t.owner_id
CROSS JOIN LATERAL (
    SELECT e.to_status
    FROM worklog.wl_status_events AS e
    WHERE e.ticket_id = t.ticket_id
      AND e.changed_at <= TIMESTAMP '2025-10-13 09:00' AT TIME ZONE 'Australia/Sydney'
    ORDER BY e.changed_at DESC, e.event_id DESC
    LIMIT 1) AS s
WHERE t.lane = 'run'
  AND s.to_status NOT IN ('done', 'cancelled')
ORDER BY state, t.created_at;

\echo '== Q3. One week of asks, counted by hand (13 invented asks, 6 to 10 October)'
WITH asks (channel, has_ticket, hours) AS (
    VALUES ('Slack message', true, 2.0), ('Slack message', true, 1.5),
           ('Slack message', false, 0.5), ('Slack message', false, 1.0), ('Slack message', false, 2.0),
           ('Email', true, 4.0), ('Email', true, 2.5), ('Email', false, 1.5),
           ('In person', false, 1.0), ('In person', false, 0.5),
           ('Failed job', true, 3.0), ('Failed job', true, 2.0), ('Failed job', true, 1.0)
)
SELECT coalesce(channel, 'All')                       AS channel,
       count(*)                                      AS asks,
       count(*) FILTER (WHERE has_ticket)            AS on_the_board,
       count(*) FILTER (WHERE NOT has_ticket)        AS invisible,
       coalesce(sum(hours) FILTER (WHERE NOT has_ticket), 0) AS invisible_hours
FROM asks
GROUP BY ROLLUP (channel)
ORDER BY grouping(channel), channel;

\echo '== Q4. How many new run-lane tickets does the log hold for that week, and in a usual week?'
SELECT count(*) FILTER (WHERE (created_at AT TIME ZONE 'Australia/Sydney')::date
                        BETWEEN DATE '2025-10-06' AND DATE '2025-10-12')     AS week_of_6_october,
       round(count(*) / 40.0, 1)                                             AS average_of_40_weeks
FROM worklog.wl_tickets
WHERE lane = 'run'
  AND (created_at AT TIME ZONE 'Australia/Sydney')::date BETWEEN DATE '2025-01-06' AND DATE '2025-10-12';

\echo '== Q5. Where does a run-lane ticket spend its days? Finished before 13 October'
WITH spells AS (
    SELECT e.ticket_id,
           e.to_status,
           lead(e.changed_at) OVER (PARTITION BY e.ticket_id
                                    ORDER BY e.changed_at, e.event_id) - e.changed_at AS stayed
    FROM worklog.wl_status_events AS e
    JOIN worklog.wl_tickets AS t USING (ticket_id)
    WHERE t.lane = 'run'
      AND t.outcome_status = 'done'
      AND t.closed_at < TIMESTAMP '2025-10-13 09:00' AT TIME ZONE 'Australia/Sydney'
)
SELECT CASE to_status WHEN 'ready' THEN '1 Ready'
                      WHEN 'in_progress' THEN '2 Doing'
                      ELSE '3 Stopped' END                                    AS state,
       count(DISTINCT ticket_id)                                              AS tickets,
       round(sum(extract(epoch FROM stayed)) / 86400, 1)                       AS days,
       round(100 * sum(extract(epoch FROM stayed))
                 / sum(sum(extract(epoch FROM stayed))) OVER (), 1)            AS pct_of_days
FROM spells
WHERE stayed IS NOT NULL
GROUP BY 1
ORDER BY 1;

\echo '== Q6. How much work is in one of those tickets?'
SELECT count(DISTINCT t.ticket_id)                                          AS tickets,
       round(sum(e.hours) / count(DISTINCT t.ticket_id), 1)                 AS average_hours
FROM worklog.wl_tickets AS t
JOIN worklog.wl_time_entries AS e USING (ticket_id)
WHERE t.lane = 'run'
  AND t.outcome_status = 'done'
  AND t.closed_at < TIMESTAMP '2025-10-13 09:00' AT TIME ZONE 'Australia/Sydney';

\echo '== Q7. When a run-lane ticket stops, who can start it again? Cleared before 13 October'
SELECT CASE WHEN b.owner_team = 'Data Team' THEN '1 The data team itself'
            WHEN b.owner_team IN ('Platform Hosting', 'Security') THEN '2 Hosting and security'
            WHEN b.owner_team IN ('Finance', 'Marketing', 'Trading', 'Legal and Privacy') THEN '3 The people who asked, or who approve'
            ELSE '4 Teams that own a source' END                            AS who_can_clear_it,
       count(*)                                                             AS stops,
       round(avg(extract(epoch FROM b.resolved_at - b.opened_at)) / 86400, 1) AS average_days
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.lane = 'run'
  AND b.resolved_at < TIMESTAMP '2025-10-13 09:00' AT TIME ZONE 'Australia/Sydney'
GROUP BY 1
ORDER BY 1;

\echo '== Q8. What became of the eight tickets on the first board?'
SELECT t.ticket_id,
       to_char(t.closed_at AT TIME ZONE 'Australia/Sydney', 'DD Mon')         AS closed,
       t.outcome_status,
       (SELECT string_agg(b.owner_team || ' from ' || to_char(b.opened_at AT TIME ZONE 'Australia/Sydney', 'DD Mon HH24:MI'), ', ')
        FROM worklog.wl_blockers AS b
        WHERE b.ticket_id = t.ticket_id)                                    AS stopped_by
FROM worklog.wl_tickets AS t
WHERE t.lane = 'run'
  AND t.created_at <= TIMESTAMP '2025-10-13 09:00' AT TIME ZONE 'Australia/Sydney'
  AND t.closed_at  >  TIMESTAMP '2025-10-13 09:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY t.closed_at;

\echo '== Check for DF8-14-A. The same board at 09:00 on Monday 24 March'
SELECT CASE s.to_status WHEN 'ready' THEN '1 Ready'
                        WHEN 'in_progress' THEN '2 Doing'
                        WHEN 'blocked' THEN '3 Stopped' END               AS state,
       count(*)                                                          AS tickets,
       count(*) FILTER (WHERE m.role = 'Platform Engineer')              AS platform_engineer,
       count(*) FILTER (WHERE m.role = 'BI Analyst')                     AS bi_analyst,
       count(*) FILTER (WHERE m.role LIKE '%Engineer' AND m.role <> 'Platform Engineer') AS other_engineers,
       string_agg(t.ticket_id, ', ' ORDER BY t.ticket_id)                AS which
FROM worklog.wl_tickets AS t
JOIN worklog.wl_team_members AS m ON m.member_id = t.owner_id
CROSS JOIN LATERAL (
    SELECT e.to_status
    FROM worklog.wl_status_events AS e
    WHERE e.ticket_id = t.ticket_id
      AND e.changed_at <= TIMESTAMP '2025-03-24 09:00' AT TIME ZONE 'Australia/Sydney'
    ORDER BY e.changed_at DESC, e.event_id DESC
    LIMIT 1) AS s
WHERE t.lane = 'run'
  AND s.to_status NOT IN ('done', 'cancelled')
GROUP BY 1
ORDER BY 1;

\echo '== Check for DF8-14-A. Who were the three stopped tickets waiting for?'
SELECT b.ticket_id, t.title, b.blocker_type, b.owner_team
FROM worklog.wl_blockers AS b
JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE t.lane = 'run'
  AND b.opened_at   <= TIMESTAMP '2025-03-24 09:00' AT TIME ZONE 'Australia/Sydney'
  AND b.resolved_at >  TIMESTAMP '2025-03-24 09:00' AT TIME ZONE 'Australia/Sydney'
ORDER BY b.ticket_id;
