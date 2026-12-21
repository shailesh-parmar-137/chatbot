\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(55432001);
SELECT NOT EXISTS (SELECT FROM chatbot.migrations WHERE version = 6) AS pending \gset
\if :pending
-- Store a fixed review category only. No matched values, slugs or source text.
ALTER TABLE chatbot.sync_runs
    DROP CONSTRAINT sync_runs_failure_reason_check,
    ADD CONSTRAINT sync_runs_failure_reason_check CHECK (failure_reason IN (
        'timeout', 'connection', 'redirect', 'http_status', 'invalid_catalog',
        'embedding', 'publication', 'interrupted', 'blocked_content'
    ));
INSERT INTO chatbot.migrations(version) VALUES (6);
\endif
COMMIT;
