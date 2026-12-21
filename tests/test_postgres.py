"""Opt-in integration tests for the private cluster. All synthetic fixtures roll back."""

import os
import pwd
from contextlib import contextmanager
from unittest.mock import Mock
from uuid import uuid4

import psycopg
import pytest

from app import access, chat, database, manage_project, projects, store
from app.connectors import CatalogBatch, Counts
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
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("UPDATE chatbot.projects SET enabled=false WHERE false")
        conn.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("UPDATE chatbot.projects SET profile=NULL WHERE false")
        conn.rollback()


@pytest.fixture
def owner():
    with (
        psycopg.connect(
            user=pwd.getpwuid(os.getuid()).pw_name, **database.connection_options()
        ) as conn,
        conn.transaction(force_rollback=True),
    ):
        yield conn


@pytest.fixture
def isolated(monkeypatch, owner):
    # Only fixture setup and operator commands use the owner role.
    tenant = "fixture-" + uuid4().hex
    conn = owner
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
    monkeypatch.setattr(access, "session", scoped)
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
            scope,
            store.begin_run(scope, "staging"),
            [dict(sample(price), name=f"Vanilla {price}")],
            [[1, 0]],
            "fake",
        )
    for tenant, project, price in scenarios:
        scope = Scope(tenant_id=tenant, project_id=project)
        with store.session(scope) as conn:
            # No application WHERE filter. RLS must still exclude the other projects.
            assert conn.execute(
                "SELECT price::text FROM chatbot.products ORDER BY embedding <=> '[1,0]'::vector"
            ).fetchall() == [{"price": price}]
            index = store.Index(conn, store.active(conn, scope))
            profile = projects.load_project().model_copy(update={"scope": scope})
            model = Mock()
            model.embed.return_value = [[1, 0]]
            response = chat.answer("vanilla price", index, model, project=profile)
            assert response["sources"] == [{"slug": "same", "name": f"Vanilla {price}"}]
            assert response["answer"].endswith(f"₹{price}")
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
    counts = Counts(2, 3, 2)
    for price in ("20", "20.00"):
        batch = CatalogBatch([sample(price)], counts)
        assert refresh(scope, lambda: batch, Encoder()) == counts
        with store.session(scope) as conn:
            index = store.Index(conn, store.active(conn, scope))
            assert index.rank([1, 0])[0][0]["price"] == "20.00"

    def broken_source():
        raise ValueError("sensitive detail")

    with pytest.raises(ValueError, match="collect/invalid_catalog"):
        refresh(scope, broken_source, Encoder())
    encoder = Encoder()
    encoder.embed = Mock(side_effect=RuntimeError("private"))
    with pytest.raises(ValueError, match="embed/embedding"):
        refresh(scope, lambda: batch, encoder)
    encoder.embed = Mock(return_value=[[1e100, 0]])
    with pytest.raises(ValueError, match="publish/publication"):
        refresh(scope, lambda: batch, encoder)
    with store.session(scope) as conn:
        assert store.active(conn, scope)["snapshot_id"] == index.snapshot["snapshot_id"]
        assert store.Index(conn, store.active(conn, scope)).products == index.products
    runs = store.recent_runs(scope)
    assert len(runs) == 5
    assert [r["failure_reason"] for r in runs] == [
        "publication",
        "embedding",
        "invalid_catalog",
        None,
        None,
    ]
    assert runs[2]["accepted_count"] is None
    assert [run["product_count"] for run in runs] == [None, None, None, 1, 1]
    for run in (runs[0], runs[1], runs[3], runs[4]):
        assert (run["page_count"], run["fetched_count"], run["skipped_count"]) == counts
        assert run["accepted_count"] == 1
    assert not store.recent_runs(Scope(tenant_id=isolated, project_id="two"))
    assert not store.recent_runs(Scope(tenant_id=isolated + "-b", project_id="one"))


def test_operator_profile_lifecycle(owner, isolated, monkeypatch, tmp_path):
    scope = Scope(tenant_id=isolated, project_id="one")
    draft = tmp_path / "profile.toml"
    source = (
        projects.DRAFT.read_text()
        .replace('tenant_id = "winkies"', f'tenant_id = "{isolated}"')
        .replace('project_id = "winkies"', 'project_id = "one"')
    )
    draft.write_text(source)
    monkeypatch.setattr(projects, "DRAFT", draft)
    for module in (access, projects, manage_project):
        monkeypatch.setattr(module, "WINKIES", scope)

    def run(action):
        return manage_project.manage(owner, action)

    with pytest.raises(ValueError):
        run("enable")
    assert run("bootstrap")["revision"] == 1
    initial = run("status")
    draft.write_text(source.replace('connector = "synnnc_catalog"', ""))
    with pytest.raises(ValueError):
        run("apply")
    assert run("status") == initial
    assert access.current_profile().revision == 1

    run("disable")
    draft.write_text(
        source.replace("show_suggestions = true", "show_suggestions = false")
    )
    assert not run("apply")["enabled"]
    assert not run("bootstrap")["enabled"]
    for importer in (True, False):
        with pytest.raises(access.Unavailable):
            access.current_profile(importer=importer)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        store.begin_run(scope, "staging")
    run("enable")
    assert not access.current_profile().project.show_suggestions
    assert access.current_profile(importer=True).revision == 4
    assert (
        owner.execute(
            "SELECT count(*) FROM chatbot.projects WHERE tenant_id IN (%s,%s) AND revision=0",
            (isolated, isolated + "-b"),
        ).fetchone()["count"]
        == 3
    )


def test_missing_and_mismatched_scope_reject_writes(owner, isolated):
    with owner.transaction():
        owner.execute("SET LOCAL ROLE chatbot_importer")
        for tenant, project in [
            ("", ""),
            (isolated, "missing"),
            (isolated + "-unknown", "one"),
        ]:
            database.set_scope(owner, tenant, project)
            assert not owner.execute("SELECT * FROM chatbot.projects").fetchall()
            with (
                pytest.raises(psycopg.errors.InsufficientPrivilege),
                owner.transaction(),
            ):
                owner.execute(
                    """INSERT INTO chatbot.sync_runs(tenant_id,project_id,run_id,source)
                       VALUES (%s,'one',%s,'staging')""",
                    (isolated, uuid4()),
                )
