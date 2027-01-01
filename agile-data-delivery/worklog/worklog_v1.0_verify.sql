-- worklog_v1.0_verify.sql: run after worklog_v1.0_schema.sql and worklog_v1.0_seed.sql.
-- Every date is converted with AT TIME ZONE, so the session time zone does not matter.
-- Every value in the "failures" column must be 0.
\set ON_ERROR_STOP on
\pset footer off

\echo '== Row counts'
SELECT 'wl_team_members' AS table_name, count(*) AS rows FROM worklog.wl_team_members
UNION ALL SELECT 'wl_sprints',       count(*) FROM worklog.wl_sprints
UNION ALL SELECT 'wl_tickets',       count(*) FROM worklog.wl_tickets
UNION ALL SELECT 'wl_status_events', count(*) FROM worklog.wl_status_events
UNION ALL SELECT 'wl_blockers',      count(*) FROM worklog.wl_blockers
UNION ALL SELECT 'wl_time_entries',  count(*) FROM worklog.wl_time_entries
UNION ALL SELECT 'wl_incidents',     count(*) FROM worklog.wl_incidents;

\echo '== Consistency checks (foreign keys are enforced by the schema)'
WITH moves AS (
    SELECT *, lag(to_status)  OVER w AS prev_to,
              lag(changed_at) OVER w AS prev_at,
              row_number()    OVER (PARTITION BY ticket_id ORDER BY event_id DESC) AS from_last
    FROM worklog.wl_status_events
    WINDOW w AS (PARTITION BY ticket_id ORDER BY event_id)
)
SELECT 'time entry lane differs from ticket lane' AS check_name, count(*) AS failures
FROM worklog.wl_time_entries e JOIN worklog.wl_tickets t USING (ticket_id) WHERE e.lane <> t.lane
UNION ALL SELECT 'time entry outside ticket start and close', count(*)
FROM worklog.wl_time_entries e JOIN worklog.wl_tickets t USING (ticket_id)
WHERE e.work_date < (t.started_at AT TIME ZONE 'Australia/Sydney')::date OR e.work_date > (t.closed_at AT TIME ZONE 'Australia/Sydney')::date
UNION ALL SELECT 'time logged on a day the ticket was blocked all day', count(*)
FROM worklog.wl_time_entries e JOIN worklog.wl_blockers b USING (ticket_id)
WHERE e.work_date > (b.opened_at AT TIME ZONE 'Australia/Sydney')::date AND e.work_date < (b.resolved_at AT TIME ZONE 'Australia/Sydney')::date
UNION ALL SELECT 'status move does not follow the previous one', count(*)
FROM moves WHERE from_status IS DISTINCT FROM prev_to OR changed_at < prev_at
UNION ALL SELECT 'finished ticket whose last status is not its outcome', count(*)
FROM moves m JOIN worklog.wl_tickets t USING (ticket_id)
WHERE m.from_last = 1 AND t.outcome_status <> 'open' AND m.to_status <> t.outcome_status
UNION ALL SELECT 'blocker with no matching blocked status event', count(*)
FROM worklog.wl_blockers b WHERE NOT EXISTS (
    SELECT 1 FROM worklog.wl_status_events s
    WHERE s.ticket_id = b.ticket_id AND s.to_status = 'blocked' AND s.changed_at = b.opened_at)
UNION ALL SELECT 'sprint counts differ from its tickets', count(*)
FROM worklog.wl_sprints s CROSS JOIN LATERAL (
    SELECT count(*) AS planned,
           count(*) FILTER (WHERE t.outcome_status = 'done' AND (t.closed_at AT TIME ZONE 'Australia/Sydney')::date <= s.end_date) AS completed
    FROM worklog.wl_tickets t WHERE t.sprint_id = s.sprint_id) x
WHERE s.planned_items <> x.planned OR s.completed_items <> x.completed
UNION ALL SELECT 'incident record without a run-lane incident ticket', count(*)
FROM worklog.wl_incidents i JOIN worklog.wl_tickets t USING (ticket_id)
WHERE t.work_type <> 'incident' OR t.lane <> 'run' OR i.sbt_event_ref IS DISTINCT FROM t.sbt_event_ref
UNION ALL SELECT 'incident ticket without an incident record', count(*)
FROM worklog.wl_tickets t WHERE t.work_type = 'incident'
AND NOT EXISTS (SELECT 1 FROM worklog.wl_incidents i WHERE i.ticket_id = t.ticket_id);

\echo '== Full-year hours by lane'
SELECT lane, sum(hours) AS hours, round(100 * sum(hours) / sum(sum(hours)) OVER (), 1) AS pct
FROM worklog.wl_time_entries GROUP BY lane ORDER BY lane;

\echo '== Anchor events'
SELECT t.sbt_event_ref, min(i.detected_at AT TIME ZONE 'Australia/Sydney')::date AS incident_date, max(i.severity) AS severity,
       count(DISTINCT t.ticket_id) AS tickets, count(DISTINCT b.blocker_id) AS blockers
FROM worklog.wl_tickets t
LEFT JOIN worklog.wl_incidents i USING (ticket_id)
LEFT JOIN worklog.wl_blockers b USING (ticket_id)
WHERE t.sbt_event_ref IS NOT NULL GROUP BY 1 ORDER BY 2;

\echo '== Stores named in ticket titles (all are SBT stores in Volume 1)'
SELECT split_part(title, ': ', 2) AS store, count(*) AS tickets
FROM worklog.wl_tickets
WHERE title ~ '^(Rerun late sales load|Correct store mapping|Explain a stock variance|Grant report access|Backfill missing readings): '
GROUP BY 1 ORDER BY 1;
