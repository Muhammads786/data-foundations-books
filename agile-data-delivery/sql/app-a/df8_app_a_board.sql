-- Data Foundations Series, Volume 8: Agile Data Delivery
-- df8_app_a_board.sql: Appendix A, PostgreSQL work-log and board setup
-- Appendix file version: v0.1. Needs: SBT work log v1.0 (LOCKED). PostgreSQL 14 or later. Read-only.
-- Run: psql -X -d sbt_worklog -f df8_app_a_board.sql

\set ON_ERROR_STOP on
\pset null '(none)'
\pset footer off

\echo '== A1. Row counts'
SELECT 'wl_team_members' AS table_name, count(*) AS rows FROM worklog.wl_team_members
UNION ALL SELECT 'wl_sprints', count(*) FROM worklog.wl_sprints
UNION ALL SELECT 'wl_tickets', count(*) FROM worklog.wl_tickets
UNION ALL SELECT 'wl_status_events', count(*) FROM worklog.wl_status_events
UNION ALL SELECT 'wl_blockers', count(*) FROM worklog.wl_blockers
UNION ALL SELECT 'wl_time_entries', count(*) FROM worklog.wl_time_entries
UNION ALL SELECT 'wl_incidents', count(*) FROM worklog.wl_incidents;

\echo '== A2. The board at one moment: 10:00 on Monday 3 November 2025'
WITH now_at AS (
    SELECT TIMESTAMP '2025-11-03 10:00' AT TIME ZONE 'Australia/Sydney' AS t
), latest AS (
    SELECT DISTINCT ON (e.ticket_id) e.ticket_id, e.to_status
    FROM worklog.wl_status_events AS e, now_at
    WHERE e.changed_at <= now_at.t
    ORDER BY e.ticket_id, e.changed_at DESC, e.event_id DESC
)
SELECT t.lane,
       count(*) FILTER (WHERE l.to_status = 'backlog')     AS backlog,
       count(*) FILTER (WHERE l.to_status = 'ready')       AS ready,
       count(*) FILTER (WHERE l.to_status = 'in_progress') AS in_progress,
       count(*) FILTER (WHERE l.to_status = 'blocked')     AS blocked,
       count(*) FILTER (WHERE l.to_status = 'in_review')   AS in_review
FROM latest AS l JOIN worklog.wl_tickets AS t USING (ticket_id)
WHERE l.to_status NOT IN ('done', 'cancelled')
GROUP BY t.lane
ORDER BY t.lane;

\echo '== A3. Why the clock matters: upstream blockers opened from January to March'
SELECT count(*) FILTER (
           WHERE opened_at >= TIMESTAMP '2025-01-01' AT TIME ZONE 'Australia/Sydney'
             AND opened_at <  TIMESTAMP '2025-04-01' AT TIME ZONE 'Australia/Sydney') AS sydney_days,
       count(*) FILTER (
           WHERE opened_at >= TIMESTAMP '2025-01-01' AT TIME ZONE 'UTC'
             AND opened_at <  TIMESTAMP '2025-04-01' AT TIME ZONE 'UTC') AS utc_days
FROM worklog.wl_blockers
WHERE blocker_type = 'upstream_change';
