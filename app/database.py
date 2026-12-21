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


@contextmanager
def session(scope: Scope, *, importer=False):
    with connect(importer=importer) as conn:
        if not importer:
            conn.execute("SET TRANSACTION READ ONLY")
        set_scope(conn, scope.tenant_id, scope.project_id)
        yield conn
