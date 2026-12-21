"""Opt-in integration tests for the private cluster. All synthetic fixtures roll back."""

import os
import pwd
from contextlib import contextmanager
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import dict_row

from app import database, store
from app.projects import Scope

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_LOCAL_POSTGRES") != "1", reason="requires private local cluster"
)


@pytest.mark.parametrize("importer", [True, False])
def test_runtime_role_and_connection_reuse(importer):
    with database.connect(importer=importer) as conn:
        role = conn.execute("""SELECT rolname, rolsuper, rolbypassrls FROM pg_roles
                            WHERE rolname=current_user""").fetchone()
        assert role["rolname"] == ("chatbot_importer" if importer else "chatbot_reader")
        assert not role["rolsuper"] and not role["rolbypassrls"]
        for end in [conn.commit, conn.rollback]:
            assert not conn.execute("SELECT * FROM chatbot.projects").fetchall()
            database.set_scope(conn, "winkies", "winkies")
            assert len(conn.execute("SELECT * FROM chatbot.projects").fetchall()) == 1
            end()
            assert not conn.execute("SELECT * FROM chatbot.products").fetchall()
            database.set_scope(conn, "other", "winkies")
            assert not conn.execute("SELECT * FROM chatbot.projects").fetchall()
            end()
        if not importer:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("UPDATE chatbot.projects SET enabled=false WHERE false")
            conn.rollback()


@pytest.fixture
def isolated(monkeypatch):
    # Use the owner only to seed test memberships. All app SQL runs under SET ROLE.
    tenant = "fixture-" + uuid4().hex
    with psycopg.connect(
        host=str(database.SOCKET),
        port=55432,
        dbname="chatbot_db",
        user=pwd.getpwuid(os.getuid()).pw_name,
        row_factory=dict_row,
    ) as conn:
        with conn.transaction(force_rollback=True):
            for t in [tenant, tenant + "-b"]:
                conn.execute("INSERT INTO chatbot.tenants VALUES (%s,'Fixture')", (t,))
                for p in ["one", "two"]:
                    conn.execute(
                        """INSERT INTO chatbot.projects(tenant_id,project_id,name,enabled)
                        VALUES(%s,%s,'Fixture',true)""",
                        (t, p),
                    )
                    for principal in ("chatbot_importer", "chatbot_reader"):
                        conn.execute(
                            "INSERT INTO chatbot.project_access VALUES(%s,%s,%s)",
                            (principal, t, p),
                        )

            @contextmanager
            def scoped(scope, *, importer=False):
                with conn.transaction():
                    conn.execute(
                        "SET LOCAL ROLE chatbot_importer"
                        if importer
                        else "SET LOCAL ROLE chatbot_reader"
                    )
                    database.set_scope(conn, scope.tenant_id, scope.project_id)
                    yield conn
                    conn.execute("RESET ROLE")

            monkeypatch.setattr(store, "session", scoped)
            yield tenant


def sample(price):
    return dict(slug="same", name="Vanilla", price=price, description="", pack="")


def test_vector_and_write_isolation(isolated):
    scenarios = [
        (isolated, "one", "12.00"),
        (isolated, "two", "23.00"),
        (isolated + "-b", "one", "34.00"),
    ]
    for tenant, project, price in scenarios:
        scope = Scope(tenant_id=tenant, project_id=project)
        store.publish(
            scope, store.begin_run(scope, "staging"), [sample(price)], [[1, 0]], "fake"
        )
    for tenant, project, price in scenarios:
        scope = Scope(tenant_id=tenant, project_id=project)
        with store.session(scope) as conn:
            # No application WHERE filter. RLS must still exclude the other projects.
            assert conn.execute(
                "SELECT price::text FROM chatbot.products ORDER BY embedding <=> '[1,0]'::vector"
            ).fetchall() == [{"price": price}]
            assert (
                store.Index(conn, store.active(conn, scope)).rank([1, 0])[0][0]["price"]
                == price
            )
        with (
            pytest.raises(psycopg.errors.InsufficientPrivilege),
            store.session(scope, importer=True) as conn,
        ):
            conn.execute(
                """INSERT INTO chatbot.sync_runs(tenant_id,project_id,run_id,source)
                VALUES (%s,%s,%s,'staging')""",
                (tenant, "two" if project == "one" else "one", uuid4()),
            )


def test_failed_publish_and_out_of_order_runs(isolated):
    scope = Scope(tenant_id=isolated, project_id="one")
    older = store.begin_run(scope, "staging")
    valid = store.begin_run(scope, "staging")
    store.publish(scope, valid, [sample("10")], [[1, 0]], "fake")
    with pytest.raises(ValueError, match="newer"):
        store.publish(scope, older, [sample("20")], [[1, 0]], "fake")
    failed = store.begin_run(scope, "staging")
    # PostgreSQL rejects an oversized float after the snapshot insert.
    with pytest.raises(psycopg.Error):
        store.publish(scope, failed, [sample("20")], [[1e100, 0]], "fake")
    store.fail_run(scope, failed, "publish")
    with store.session(scope, importer=True) as conn:
        assert (
            conn.execute("SELECT count(*) FROM chatbot.snapshots").fetchone()["count"]
            == 1
        )
        assert (
            conn.execute(
                "SELECT status FROM chatbot.sync_runs WHERE run_id=%s", (failed,)
            ).fetchone()["status"]
            == "failed"
        )
    with store.session(scope) as conn:
        assert store.active(conn, scope)["snapshot_id"] == valid
    newest = store.begin_run(scope, "staging")
    store.publish(scope, newest, [sample("30")], [[1, 0]], "fake")
    with store.session(scope) as conn:
        assert store.active(conn, scope)["snapshot_id"] == newest
        assert (
            conn.execute("SELECT count(*) FROM chatbot.products").fetchone()["count"]
            == 1
        )


def test_reusable_ingestion_and_failed_refresh(isolated):
    from app.knowledge.ingestion import refresh

    class Encoder:
        identity = "example-v1"

        def embed(self, texts):
            return [[1.0, 0.0] for _ in texts]

    scope = Scope(tenant_id=isolated, project_id="one")
    for collect in [lambda: [sample("20")], lambda: [sample("20.00")]]:
        assert refresh(scope, collect, Encoder()) == 1
        with store.session(scope) as conn:
            index = store.Index(conn, store.active(conn, scope))
            assert index.rank([1, 0])[0][0]["price"] == "20.00"
    with pytest.raises(ValueError):
        refresh(scope, lambda: [], Encoder())
    with store.session(scope) as conn:
        assert store.Index(conn, store.active(conn, scope)).products == index.products
