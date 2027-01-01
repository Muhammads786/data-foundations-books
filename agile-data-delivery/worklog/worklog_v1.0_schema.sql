-- Data Foundations Series, Volume 8: Agile Data Delivery
-- worklog_v1.0_schema.sql (LOCKED 26 December 2026): the simulated Southern Bless Traders (SBT) work log.
-- PostgreSQL 14 or later. Safe to rerun: it drops and rebuilds ONLY the worklog schema.
-- The data is simulated (seed 2026). It teaches measurement. It does not prove
-- that one way of working beats another.

\set ON_ERROR_STOP on

DROP SCHEMA IF EXISTS worklog CASCADE;
CREATE SCHEMA worklog;

CREATE TABLE worklog.wl_team_members (
    member_id     integer PRIMARY KEY,
    full_name     text NOT NULL UNIQUE,
    role          text NOT NULL,
    lane_default  text NOT NULL CHECK (lane_default IN ('project', 'run')),
    weekly_hours  numeric(4,1) NOT NULL CHECK (weekly_hours > 0 AND weekly_hours <= 38),
    active_from   date NOT NULL,
    active_to     date,
    CHECK (active_to IS NULL OR active_to >= active_from)
);

-- Derived counts: planned_items = project tickets committed to the sprint;
-- completed_items = those with outcome 'done' closed on or before end_date.
CREATE TABLE worklog.wl_sprints (
    sprint_id        integer PRIMARY KEY,
    start_date       date NOT NULL UNIQUE,
    end_date         date NOT NULL,
    product_goal     text NOT NULL,
    planned_items    integer NOT NULL CHECK (planned_items >= 0),
    completed_items  integer NOT NULL CHECK (completed_items BETWEEN 0 AND planned_items),
    CHECK (end_date = start_date + 13)
);

CREATE TABLE worklog.wl_tickets (
    ticket_id         text PRIMARY KEY CHECK (ticket_id ~ '^DT-[0-9]{4}$'),
    title             text NOT NULL,
    lane              text NOT NULL CHECK (lane IN ('project', 'run')),
    work_type         text NOT NULL CHECK (work_type IN (
                          'release', 'build', 'migration', 'discovery', 'governance',
                          'incident', 'data_fix', 'backfill', 'reconciliation',
                          'adhoc_request', 'access_request', 'maintenance', 'retirement')),
    class_of_service  text NOT NULL CHECK (class_of_service IN (
                          'expedite', 'fixed_date', 'standard', 'intangible')),
    -- The six Volume 1 lifecycle stages, exactly.
    lifecycle_stage   text NOT NULL CHECK (lifecycle_stage IN (
                          'source', 'capture', 'store', 'process', 'serve', 'retain_or_delete')),
    product_area      text NOT NULL,
    -- The sprint the ticket was FIRST committed to. It is not changed on carry-over.
    -- Run-lane tickets do not belong to a sprint.
    sprint_id         integer REFERENCES worklog.wl_sprints (sprint_id),
    owner_id          integer NOT NULL REFERENCES worklog.wl_team_members (member_id),
    created_at        timestamptz NOT NULL,
    started_at        timestamptz,
    closed_at         timestamptz,
    outcome_status    text NOT NULL CHECK (outcome_status IN ('done', 'cancelled', 'open')),
    sbt_event_ref     text,
    CHECK ((lane = 'project') = (sprint_id IS NOT NULL)),
    CHECK ((outcome_status = 'open') = (closed_at IS NULL)),
    CHECK (started_at IS NULL OR started_at >= created_at),
    CHECK (closed_at IS NULL OR closed_at >= COALESCE(started_at, created_at))
);

CREATE TABLE worklog.wl_status_events (
    event_id     integer PRIMARY KEY,
    ticket_id    text NOT NULL REFERENCES worklog.wl_tickets (ticket_id),
    from_status  text CHECK (from_status IN ('backlog', 'ready', 'in_progress', 'blocked', 'in_review')),
    to_status    text NOT NULL CHECK (to_status IN (
                     'backlog', 'ready', 'in_progress', 'blocked', 'in_review', 'done', 'cancelled')),
    changed_at   timestamptz NOT NULL,
    actor_id     integer NOT NULL REFERENCES worklog.wl_team_members (member_id),
    CHECK (from_status IS DISTINCT FROM to_status)
);

CREATE TABLE worklog.wl_blockers (
    blocker_id    integer PRIMARY KEY,
    ticket_id     text NOT NULL REFERENCES worklog.wl_tickets (ticket_id),
    blocker_type  text NOT NULL CHECK (blocker_type IN (
                      'upstream_change', 'access_wait', 'unclear_requirement',
                      'environment', 'test_failure', 'approval_wait')),
    owner_team    text NOT NULL,   -- the team that can clear the blocker, not a team to blame
    opened_at     timestamptz NOT NULL,
    resolved_at   timestamptz,
    CHECK (resolved_at IS NULL OR resolved_at > opened_at)
);

CREATE TABLE worklog.wl_time_entries (
    entry_id   integer PRIMARY KEY,
    member_id  integer NOT NULL REFERENCES worklog.wl_team_members (member_id),
    ticket_id  text NOT NULL REFERENCES worklog.wl_tickets (ticket_id),
    work_date  date NOT NULL,
    hours      numeric(4,2) NOT NULL CHECK (hours > 0 AND hours <= 12),
    lane       text NOT NULL CHECK (lane IN ('project', 'run')),
    is_toil    boolean NOT NULL,   -- manual, repeatable work that leaves nothing better behind
    UNIQUE (member_id, ticket_id, work_date)
);

CREATE TABLE worklog.wl_incidents (
    incident_id        integer PRIMARY KEY,
    ticket_id          text NOT NULL UNIQUE REFERENCES worklog.wl_tickets (ticket_id),
    severity           text NOT NULL CHECK (severity IN ('Sev-1', 'Sev-2', 'Sev-3')),
    detected_at        timestamptz NOT NULL,
    users_notified_at  timestamptz,   -- NULL means nobody recorded telling the users
    resolved_at        timestamptz,
    root_cause_tag     text NOT NULL,
    sbt_event_ref      text,
    CHECK (users_notified_at IS NULL OR users_notified_at >= detected_at),
    CHECK (resolved_at IS NULL OR resolved_at >= detected_at)
);

CREATE INDEX ON worklog.wl_tickets (sprint_id);
CREATE INDEX ON worklog.wl_status_events (ticket_id, changed_at);
CREATE INDEX ON worklog.wl_blockers (ticket_id);
CREATE INDEX ON worklog.wl_time_entries (ticket_id);
CREATE INDEX ON worklog.wl_time_entries (work_date);
