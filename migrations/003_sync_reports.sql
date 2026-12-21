\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(55432001);
SELECT NOT EXISTS (SELECT FROM chatbot.migrations WHERE version = 3) AS pending \gset
\if :pending
-- Legacy runs and incomplete source reads have no verified totals.
ALTER TABLE chatbot.sync_runs
    ADD COLUMN page_count integer,
    ADD COLUMN fetched_count integer,
    ADD COLUMN skipped_count integer,
    ADD COLUMN accepted_count integer GENERATED ALWAYS AS (fetched_count - skipped_count) STORED,
    ADD COLUMN failure_reason text CHECK (failure_reason IN (
        'timeout', 'connection', 'redirect', 'http_status', 'invalid_catalog',
        'embedding', 'publication', 'interrupted'
    )),
    ADD CONSTRAINT sync_counts_valid CHECK (
        num_nonnulls(page_count, fetched_count, skipped_count) = 0 OR
        (num_nonnulls(page_count, fetched_count, skipped_count) = 3
         AND page_count > 0 AND fetched_count >= page_count
         AND skipped_count >= 0 AND skipped_count < fetched_count)
    );
GRANT UPDATE (page_count, fetched_count, skipped_count, failure_reason)
    ON chatbot.sync_runs TO chatbot_importer;
INSERT INTO chatbot.migrations(version) VALUES (3);
\endif
COMMIT;
