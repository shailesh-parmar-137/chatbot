"""Runtime logins are restricted to the private Unix socket and their own grants."""

import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from app.projects import Scope

STORAGE = Path(__file__).resolve().parents[1] / "storage"
SOCKET = STORAGE / "postgres18"


def connection_options():
    if any(os.environ.get(key) for key in ("PGHOSTADDR", "PGSERVICE", "PGOPTIONS")):
        raise ValueError("Unexpected PostgreSQL connection overrides")
    return dict(
        host=str(SOCKET),
        port=55432,
        dbname="chatbot_db",
        connect_timeout=4,
        row_factory=dict_row,
    )


def connect(*, importer=False):
    user = "chatbot_importer" if importer else "chatbot_reader"
    return psycopg.connect(user=user, **connection_options())


def set_scope(conn, tenant, project):
    conn.execute("SET LOCAL TIME ZONE 'UTC'")
    conn.execute(
        "SELECT set_config('chatbot.tenant', %s, true), set_config('chatbot.project', %s, true)",
        (tenant, project),
    )


def verify_role(conn, *, importer=False):
    """Require the expected runtime role and effective row policies on scoped tables."""
    expected = "chatbot_importer" if importer else "chatbot_reader"
    tables = [
        "tenants",
        "project_access",
        "projects",
        "sync_runs",
        "snapshots",
        "products",
        "passages",
        "snapshot_checks",
        "sections",
    ]
    row = conn.execute(
        """SELECT current_user AS principal, count(*) AS protected
             FROM pg_catalog.pg_roles r JOIN pg_catalog.pg_class c
               ON c.relnamespace = 'chatbot'::regnamespace
            WHERE r.rolname = current_user AND NOT r.rolsuper AND NOT r.rolbypassrls
              AND c.relname = ANY(%s) AND c.relowner <> r.oid
              AND c.relforcerowsecurity AND pg_catalog.row_security_active(c.oid)""",
        (tables,),
    ).fetchone()
    if row["principal"] != expected or row["protected"] != len(tables):
        raise ValueError("Catalog access unavailable")


@contextmanager
def session(scope: Scope, *, importer=False, inspect=False):
    with connect(importer=importer) as conn:
        if inspect:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        elif not importer:
            conn.execute("SET TRANSACTION READ ONLY")
        verify_role(conn, importer=importer)
        set_scope(conn, scope.tenant_id, scope.project_id)
        yield conn
