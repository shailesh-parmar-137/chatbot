\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(55432001);
SELECT NOT EXISTS (SELECT FROM chatbot.migrations WHERE version = 2) AS pending \gset
\if :pending
ALTER TABLE chatbot.projects
    ADD COLUMN profile jsonb CHECK (jsonb_typeof(profile) = 'object'),
    ADD COLUMN revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0);
INSERT INTO chatbot.migrations(version) VALUES (2);
\endif
COMMIT;
