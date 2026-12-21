-- Run only via scripts/local-postgres.sh migrate on the private development cluster.
\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(55432001);
CREATE SCHEMA IF NOT EXISTS chatbot;
CREATE TABLE IF NOT EXISTS chatbot.migrations (
    version integer PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now()
);
SELECT NOT EXISTS (SELECT FROM chatbot.migrations WHERE version = 1) AS pending \gset
\if :pending

CREATE ROLE chatbot_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE chatbot_importer LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;

CREATE TABLE chatbot.tenants (
    tenant_id text PRIMARY KEY CHECK (tenant_id <> ''),
    name text NOT NULL
);
CREATE TABLE chatbot.projects (
    tenant_id text NOT NULL REFERENCES chatbot.tenants,
    project_id text NOT NULL CHECK (project_id <> ''),
    name text NOT NULL,
    enabled boolean NOT NULL DEFAULT false,
    active_snapshot uuid,
    PRIMARY KEY (tenant_id, project_id)
);
-- A project ID supplied by the widget or a session setting alone grants nothing.
CREATE TABLE chatbot.project_access (
    principal name NOT NULL,
    tenant_id text NOT NULL,
    project_id text NOT NULL,
    PRIMARY KEY (principal, tenant_id, project_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES chatbot.projects
);
CREATE TABLE chatbot.sync_runs (
    tenant_id text NOT NULL,
    project_id text NOT NULL,
    run_id uuid NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    source text NOT NULL CHECK (source IN ('legacy','staging')),
    status text NOT NULL DEFAULT 'running' CHECK (status IN ('running','published','failed')),
    failure_code text CHECK (failure_code IN ('collect','embed','publish','legacy')),
    PRIMARY KEY (tenant_id, project_id, run_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES chatbot.projects
);
CREATE TABLE chatbot.snapshots (
    tenant_id text NOT NULL,
    project_id text NOT NULL,
    snapshot_id uuid NOT NULL,
    synced_at timestamptz NOT NULL,
    embedding_model text NOT NULL CHECK (embedding_model <> ''),
    dimensions int NOT NULL CHECK (dimensions BETWEEN 1 AND 16000),
    product_count int NOT NULL CHECK (product_count > 0),
    PRIMARY KEY (tenant_id, project_id, snapshot_id),
    UNIQUE (tenant_id, project_id, snapshot_id, dimensions),
    FOREIGN KEY (tenant_id, project_id, snapshot_id) REFERENCES chatbot.sync_runs
);
ALTER TABLE chatbot.projects ADD FOREIGN KEY (tenant_id, project_id, active_snapshot)
    REFERENCES chatbot.snapshots;
CREATE TABLE chatbot.products (
    tenant_id text NOT NULL,
    project_id text NOT NULL,
    snapshot_id uuid NOT NULL,
    slug text NOT NULL CHECK (slug <> ''),
    name text NOT NULL CHECK (name <> ''),
    price numeric(11,2) CHECK (price >= 0 AND price <> 'NaN'::numeric),
    pack text NOT NULL,
    description text NOT NULL,
    embedding public.vector NOT NULL CHECK (public.vector_norm(embedding) > 0),
    dimensions int GENERATED ALWAYS AS (public.vector_dims(embedding)) STORED,
    PRIMARY KEY (tenant_id, project_id, snapshot_id, slug),
    FOREIGN KEY (tenant_id, project_id, snapshot_id, dimensions) REFERENCES chatbot.snapshots (tenant_id, project_id, snapshot_id, dimensions)
);

INSERT INTO chatbot.tenants VALUES ('winkies','Winkies');
INSERT INTO chatbot.projects (tenant_id,project_id,name,enabled)
    VALUES ('winkies','winkies','Winkies staging catalog',true);
INSERT INTO chatbot.project_access VALUES
    ('chatbot_reader','winkies','winkies'), ('chatbot_importer','winkies','winkies');

REVOKE ALL ON SCHEMA chatbot FROM PUBLIC;
GRANT USAGE ON SCHEMA chatbot TO chatbot_reader, chatbot_importer;
GRANT SELECT ON chatbot.project_access, chatbot.projects, chatbot.snapshots,
    chatbot.products TO chatbot_reader, chatbot_importer;
GRANT SELECT, INSERT ON chatbot.sync_runs TO chatbot_importer;
GRANT UPDATE (status, failure_code, finished_at) ON chatbot.sync_runs TO chatbot_importer;
GRANT INSERT ON chatbot.snapshots, chatbot.products TO chatbot_importer;
GRANT UPDATE (active_snapshot) ON chatbot.projects TO chatbot_importer;

-- No runtime role can list tenants, create memberships or activate projects.
ALTER TABLE chatbot.tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.tenants FORCE ROW LEVEL SECURITY;
ALTER TABLE chatbot.project_access ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.project_access FORCE ROW LEVEL SECURITY;
CREATE POLICY own_access ON chatbot.project_access FOR SELECT USING (
    principal = current_user
    AND tenant_id = current_setting('chatbot.tenant',true)
    AND project_id = current_setting('chatbot.project',true)
);

ALTER TABLE chatbot.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.projects FORCE ROW LEVEL SECURITY;
CREATE POLICY enabled_project ON chatbot.projects USING (
    enabled AND (tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.project_access)
);

ALTER TABLE chatbot.sync_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.sync_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_runs ON chatbot.sync_runs FOR ALL TO chatbot_importer
    USING ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects));

ALTER TABLE chatbot.snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.snapshots FORCE ROW LEVEL SECURITY;
CREATE POLICY publish_snapshot ON chatbot.snapshots FOR ALL TO chatbot_importer
    USING ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects));
CREATE POLICY active_snapshot ON chatbot.snapshots FOR SELECT TO chatbot_reader
    USING ((tenant_id,project_id,snapshot_id) IN
           (SELECT tenant_id,project_id,active_snapshot FROM chatbot.projects));

ALTER TABLE chatbot.products ENABLE ROW LEVEL SECURITY;
ALTER TABLE chatbot.products FORCE ROW LEVEL SECURITY;
CREATE POLICY publish_products ON chatbot.products FOR ALL TO chatbot_importer
    USING ((tenant_id,project_id) IN (SELECT tenant_id,project_id FROM chatbot.projects));
CREATE POLICY active_products ON chatbot.products FOR SELECT TO chatbot_reader
    USING ((tenant_id,project_id,snapshot_id) IN
           (SELECT tenant_id,project_id,active_snapshot FROM chatbot.projects));

INSERT INTO chatbot.migrations(version) VALUES (1);
\endif
COMMIT;
