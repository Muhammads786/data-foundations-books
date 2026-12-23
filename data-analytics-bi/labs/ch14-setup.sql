-- Run ONCE as the SCT practice database owner; df3_lab must already exist.
-- Do not run against production or as the learner.
CREATE SCHEMA IF NOT EXISTS bi_semantic;
GRANT USAGE ON SCHEMA dw, clean TO df3_lab;
GRANT SELECT ON ALL TABLES IN SCHEMA dw, clean TO df3_lab;
GRANT USAGE, CREATE ON SCHEMA bi_semantic TO df3_lab;
