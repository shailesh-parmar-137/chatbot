\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(55432001);
SELECT NOT EXISTS (SELECT FROM chatbot.migrations WHERE version = 7) AS pending \gset
\if :pending
CREATE TABLE chatbot.sections (
    tenant_id text NOT NULL,
    project_id text NOT NULL,
    snapshot_id uuid NOT NULL,
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    slug text NOT NULL,
    title text NOT NULL,
    body text NOT NULL,
    embedding public.vector NOT NULL CHECK (public.vector_norm(embedding) > 0),
    dimensions int GENERATED ALWAYS AS (public.vector_dims(embedding)) STORED,
    PRIMARY KEY (tenant_id, project_id, snapshot_id, ordinal),
    FOREIGN KEY (tenant_id, project_id, snapshot_id, dimensions)
        REFERENCES chatbot.snapshots (tenant_id, project_id, snapshot_id, dimensions)
);
GRANT SELECT ON chatbot.sections TO chatbot_reader;
GRANT SELECT, INSERT ON chatbot.sections TO chatbot_importer;
ALTER TABLE chatbot.sections ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.sections FORCE ROW LEVEL SECURITY;
CREATE POLICY publish_sections ON chatbot.sections FOR ALL TO chatbot_importer
    USING ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects));
CREATE POLICY active_sections ON chatbot.sections FOR SELECT TO chatbot_reader
    USING ((tenant_id,project_id,snapshot_id) IN
           (SELECT tenant_id,project_id,active_snapshot FROM chatbot.projects));

-- Keep v6 checksums valid for catalogs published without page sections.
ALTER FUNCTION chatbot.snapshot_checksum(text,text,uuid) RENAME TO catalog_checksum;
CREATE FUNCTION chatbot.snapshot_checksum(t text,p text,v uuid) RETURNS bytea
LANGUAGE sql STABLE STRICT SECURITY INVOKER AS $$
    SELECT CASE WHEN pages IS NULL THEN catalog ELSE sha256(catalog || pages) END
    FROM (SELECT chatbot.catalog_checksum(t,p,v) AS catalog,
          string_agg(sha256(convert_to(jsonb_build_array(ordinal,slug,title,body)::text,'UTF8')
               || public.vector_send(embedding)), ''::bytea ORDER BY ordinal) AS pages
          FROM chatbot.sections WHERE (tenant_id,project_id,snapshot_id)=(t,p,v)) s
$$;
REVOKE ALL ON FUNCTION chatbot.snapshot_checksum(text,text,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION chatbot.snapshot_checksum(text,text,uuid)
    TO chatbot_reader, chatbot_importer;
INSERT INTO chatbot.migrations(version) VALUES (7);
\endif
COMMIT;
