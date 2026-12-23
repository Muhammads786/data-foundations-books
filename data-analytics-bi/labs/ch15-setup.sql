-- Practice database owner only. Fresh isolated SCT cluster.
-- These role names must be unused; do not reuse production logins.
CREATE ROLE df3_store_s002 LOGIN NOSUPERUSER NOCREATEDB
    NOCREATEROLE NOINHERIT NOBYPASSRLS;
CREATE ROLE df3_store_unassigned LOGIN NOSUPERUSER NOCREATEDB
    NOCREATEROLE NOINHERIT NOBYPASSRLS;
GRANT USAGE ON SCHEMA bi_semantic
    TO df3_store_s002, df3_store_unassigned;
-- Configure lab authentication separately. Do not add publisher membership.
