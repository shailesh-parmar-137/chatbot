\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(55432001);
SELECT NOT EXISTS (SELECT FROM chatbot.migrations WHERE version = 4) AS pending \gset
\if :pending

CREATE TABLE chatbot.passages (
    tenant_id text NOT NULL,
    project_id text NOT NULL,
    snapshot_id uuid NOT NULL,
    slug text NOT NULL,
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    start_offset integer NOT NULL CHECK (start_offset >= 0),
    end_offset integer NOT NULL CHECK (end_offset >= start_offset),
    embedding public.vector NOT NULL CHECK (public.vector_norm(embedding) > 0),
    dimensions int GENERATED ALWAYS AS (public.vector_dims(embedding)) STORED,
    PRIMARY KEY (tenant_id, project_id, snapshot_id, slug, ordinal),
    FOREIGN KEY (tenant_id, project_id, snapshot_id, slug) REFERENCES chatbot.products,
    FOREIGN KEY (tenant_id, project_id, snapshot_id, dimensions)
        REFERENCES chatbot.snapshots (tenant_id, project_id, snapshot_id, dimensions)
);

CREATE TABLE chatbot.snapshot_checks (
    tenant_id text NOT NULL,
    project_id text NOT NULL,
    snapshot_id uuid NOT NULL,
    published_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    passage_count integer NOT NULL CHECK (passage_count > 0),
    checksum bytea NOT NULL CHECK (octet_length(checksum) = 32),
    PRIMARY KEY (tenant_id, project_id, snapshot_id),
    FOREIGN KEY (tenant_id, project_id, snapshot_id) REFERENCES chatbot.snapshots
);

-- Hash rows individually so the aggregate never builds a copy of every vector.
-- Invoker permissions and row policies apply on both publication and verification.
CREATE FUNCTION chatbot.snapshot_checksum(t text, p text, v uuid) RETURNS bytea
LANGUAGE sql STABLE STRICT SECURITY INVOKER AS $$
    SELECT sha256(
        convert_to(jsonb_build_array(t,p,v,extract(epoch FROM s.synced_at),
                    s.embedding_model,s.dimensions,s.product_count)::text,'UTF8')
        || (SELECT string_agg(sha256(
                convert_to(jsonb_build_array(r.slug,r.name,r.price,r.pack,r.description)::text,'UTF8')
                || public.vector_send(r.embedding)), ''::bytea ORDER BY r.slug COLLATE "C")
            FROM chatbot.products r
            WHERE (r.tenant_id,r.project_id,r.snapshot_id)=(t,p,v))
        || (SELECT string_agg(sha256(
                convert_to(jsonb_build_array(a.slug,a.ordinal,a.start_offset,a.end_offset)::text,'UTF8')
                || public.vector_send(a.embedding)), ''::bytea ORDER BY a.slug COLLATE "C",a.ordinal)
            FROM chatbot.passages a
            WHERE (a.tenant_id,a.project_id,a.snapshot_id)=(t,p,v))
    )
    FROM chatbot.snapshots s WHERE (s.tenant_id,s.project_id,s.snapshot_id)=(t,p,v)
$$;
REVOKE ALL ON FUNCTION chatbot.snapshot_checksum(text,text,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION chatbot.snapshot_checksum(text,text,uuid)
    TO chatbot_reader, chatbot_importer;

-- Preserve the exact original vectors. Never split an existing embedding.
INSERT INTO chatbot.passages
    (tenant_id,project_id,snapshot_id,slug,ordinal,start_offset,end_offset,embedding)
SELECT tenant_id,project_id,snapshot_id,slug,0,0,char_length(description),embedding
FROM chatbot.products;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM chatbot.snapshots s WHERE product_count <> (
            SELECT count(*) FROM chatbot.passages a
            WHERE (a.tenant_id,a.project_id,a.snapshot_id)=(s.tenant_id,s.project_id,s.snapshot_id)
        )
    ) THEN RAISE EXCEPTION 'Incomplete legacy snapshot. Restore the local backup before migrating.';
    END IF;
END $$;

INSERT INTO chatbot.snapshot_checks
    (tenant_id,project_id,snapshot_id,published_at,passage_count,checksum)
SELECT s.tenant_id,s.project_id,s.snapshot_id,r.finished_at,s.product_count,
       chatbot.snapshot_checksum(s.tenant_id,s.project_id,s.snapshot_id)
FROM chatbot.snapshots s JOIN chatbot.sync_runs r
ON (s.tenant_id,s.project_id,s.snapshot_id)=(r.tenant_id,r.project_id,r.run_id);

GRANT SELECT ON chatbot.passages, chatbot.snapshot_checks TO chatbot_reader;
GRANT SELECT, INSERT ON chatbot.passages, chatbot.snapshot_checks TO chatbot_importer;
ALTER TABLE chatbot.passages ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.passages FORCE ROW LEVEL SECURITY;
CREATE POLICY publish_passages ON chatbot.passages FOR ALL TO chatbot_importer
    USING ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects));
CREATE POLICY active_passages ON chatbot.passages FOR SELECT TO chatbot_reader
    USING ((tenant_id,project_id,snapshot_id) IN
           (SELECT tenant_id,project_id,active_snapshot FROM chatbot.projects));
ALTER TABLE chatbot.snapshot_checks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.snapshot_checks FORCE ROW LEVEL SECURITY;
CREATE POLICY publish_checks ON chatbot.snapshot_checks FOR ALL TO chatbot_importer
    USING ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects));
CREATE POLICY active_checks ON chatbot.snapshot_checks FOR SELECT TO chatbot_reader
    USING ((tenant_id,project_id,snapshot_id) IN
           (SELECT tenant_id,project_id,active_snapshot FROM chatbot.projects));

INSERT INTO chatbot.migrations(version) VALUES (4);
\endif
COMMIT;
