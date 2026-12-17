CREATE TABLE IF NOT EXISTS de_ops.ch14_runs (
    run_id text PRIMARY KEY,
    engine text NOT NULL CHECK (engine IN ('sql','spark')),
    business_date date NOT NULL,
    previous_run_id text REFERENCES de_ops.ch14_runs
);
CREATE TABLE IF NOT EXISTS de_ops.task_runs (
    run_id text NOT NULL REFERENCES de_ops.ch14_runs,
    task text NOT NULL CHECK (task IN ('extract','stage','test','publish')),
    attempt integer NOT NULL CHECK (attempt > 0),
    state text NOT NULL CHECK (state IN ('passed','failed')),
    reason text,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (run_id, task, attempt)
);
CREATE TABLE IF NOT EXISTS de_ops.ch14_extract (
    run_id text NOT NULL REFERENCES de_ops.ch14_runs,
    order_id bigint NOT NULL,
    line_number integer NOT NULL,
    net_line_amount numeric(12,2) NOT NULL,
    PRIMARY KEY (run_id, order_id, line_number)
);
CREATE TABLE IF NOT EXISTS de_ops.ch14_stage (LIKE de_ops.ch14_extract INCLUDING ALL);
CREATE TABLE IF NOT EXISTS de_ops.ch14_serving (LIKE de_ops.ch14_extract INCLUDING ALL);
CREATE TABLE IF NOT EXISTS de_ops.ch14_pointer (
    engine text NOT NULL,
    business_date date NOT NULL,
    run_id text NOT NULL REFERENCES de_ops.ch14_runs,
    PRIMARY KEY (engine, business_date)
);
