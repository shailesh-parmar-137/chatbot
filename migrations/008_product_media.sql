\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(55432001);
SELECT NOT EXISTS (SELECT FROM chatbot.migrations WHERE version = 8) AS pending \gset
\if :pending
-- Product picture and platform links for chat cards. Kept apart from the snapshot so a
-- refresh needs no embeddings. Rows are public storefront data only.
CREATE TABLE chatbot.product_media (
    tenant_id text NOT NULL,
    project_id text NOT NULL,
    slug text NOT NULL CHECK (slug <> ''),
    image text NOT NULL DEFAULT '',
    links jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(links) = 'array'),
    refreshed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, project_id, slug)
);
GRANT SELECT ON chatbot.product_media TO chatbot_reader;
GRANT SELECT, INSERT, DELETE ON chatbot.product_media TO chatbot_importer;
ALTER TABLE chatbot.product_media ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.product_media FORCE ROW LEVEL SECURITY;
CREATE POLICY publish_media ON chatbot.product_media FOR ALL TO chatbot_importer
    USING ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects))
    WITH CHECK ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects));
CREATE POLICY read_media ON chatbot.product_media FOR SELECT TO chatbot_reader
    USING ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects));
INSERT INTO chatbot.migrations(version) VALUES (8);
\endif
COMMIT;
