\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(55432001);
SELECT NOT EXISTS (SELECT FROM chatbot.migrations WHERE version = 5) AS pending \gset
\if :pending
-- Re-embedding verified records must be distinguishable from a source refresh.
ALTER TABLE chatbot.sync_runs
    DROP CONSTRAINT sync_runs_source_check,
    ADD CONSTRAINT sync_runs_source_check CHECK (source IN ('legacy','staging','reindex'));
INSERT INTO chatbot.migrations(version) VALUES (5);
\endif
COMMIT;
