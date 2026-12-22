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


def test_optional_setting_changes_leave_supported_answers_unchanged(
    owner, isolated, monkeypatch, tmp_path
):
    """SC-07: toggling an optional setting or the project switch changes no answer."""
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
    manage_project.manage(owner, "bootstrap")
    model = Mock(identity="fixture")
    model.embed.return_value = [[1, 0]]
    monkeypatch.setattr(chat, "session", store.session)
    monkeypatch.setattr(chat, "provider_for", lambda _: model)
    store.publish(
        scope,
        store.begin_run(scope, "staging"),
        [dict(sample("10"), pack="50g")],
        [[1, 0]],
        model.identity,
    )
    questions = [
        "Vanilla price",
        "Vanilla weight",
        "Vanilla price and weight",
        "Mango cheesecake price",
    ]

    def answers():
        project = access.current_profile().project
        return [chat.ask(project, q, "en") for q in questions]

    before = answers()
    assert [r["status"] for r in before] == [
        "answered",
        "answered",
        "answered",
        "unavailable",
    ]
    assert access.current_profile().project.show_suggestions
    draft.write_text(
        source.replace("show_suggestions = true", "show_suggestions = false")
    )
    manage_project.manage(owner, "apply")
    assert not access.current_profile().project.show_suggestions
    assert answers() == before
    manage_project.manage(owner, "disable")
    with pytest.raises(access.Unavailable):
        access.current_profile()
    manage_project.manage(owner, "enable")
    assert answers() == before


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


def test_passages_keep_identity_and_rank_one_match_per_record(isolated):
    from app.knowledge.ingestion import refresh

    scope = Scope(tenant_id=isolated, project_id="one")
    products = [
        dict(sample("10"), description="First part. " * 56 + "Last part costs ₹12.50."),
        dict(sample("20"), slug="two", name="Choco"),
        dict(sample("30"), slug="three", name="Roll"),
    ]
    encoder = Mock(identity="fixture:one")
    encoder.embed.side_effect = lambda texts: [
        [1, 0] if "Last part" in text else [0, 1] for text in texts
    ]
    counts = Counts(1, 3, 0)
    assert refresh(scope, lambda: CatalogBatch(products, counts), encoder) == counts
    with store.session(scope) as conn:
        snapshot = store.active(conn, scope)
        assert snapshot["passage_count"] == 10 and snapshot["product_count"] == 3
        parts = conn.execute(
            """SELECT a.slug,ordinal,start_offset,end_offset,s.embedding_model
                FROM chatbot.passages a JOIN chatbot.products p
                    USING(tenant_id,project_id,snapshot_id,slug)
                JOIN chatbot.snapshots s USING(tenant_id,project_id,snapshot_id)
                ORDER BY a.slug,ordinal"""
        ).fetchall()
        assert len(parts) == 10 and all(
            p["embedding_model"] == "fixture:one" for p in parts
        )
        assert [p["ordinal"] for p in parts if p["slug"] == "same"] == list(range(8))
        index = store.Index(conn, snapshot)
        matches = index.rank([1, 0])
        assert len(matches) == 3
        assert matches[0][0]["description"] == "Last part costs ₹12.50."
        assert matches[0][0]["slug"] == "same"
        assert matches[0][0]["price"] == "10.00"

    for docs, vectors in [
        (products, [[1, 0]] * 9),
        ([], []),
        ([products[1]] * 2, [[1, 0]] * 2),
    ]:
        run = store.begin_run(scope, "staging")
        with pytest.raises(ValueError):
            store.publish(scope, run, docs, vectors, "fixture:one")
        store.fail_run(scope, run, "publish")
        with store.session(scope) as conn:
            assert store.active(conn, scope) == snapshot

    # A removed product is not readable even by its old snapshot ID.
    run = store.begin_run(scope, "staging")
    store.publish(scope, run, [sample("40")], [[1, 0]], "fixture:two")
    with store.session(scope) as conn:
        now = store.active(conn, scope)
        assert now["snapshot_id"] == run
        assert not conn.execute(
            "SELECT * FROM chatbot.passages WHERE snapshot_id=%s",
            (snapshot["snapshot_id"],),
        ).fetchall()
        assert (
            len(conn.execute("SELECT * FROM chatbot.snapshot_checks").fetchall()) == 1
        )
        latest = store.Index(conn, now)
        assert list(latest.products) == ["same"]
        assert latest.rank([1, 0])[0][0]["price"] == "40.00"


@pytest.mark.parametrize(
    "damage",
    [
        "DELETE FROM chatbot.passages",
        "UPDATE chatbot.passages SET embedding='[0,1]'",
        "UPDATE chatbot.products SET price=999",
        "DELETE FROM chatbot.snapshot_checks",
        "UPDATE chatbot.snapshots SET embedding_model='different'",
    ],
)
def test_corrupt_copy_stops_before_inference_or_source(
    isolated, owner, monkeypatch, damage
):
    scope = Scope(tenant_id=isolated, project_id="one")
    project = projects.load_project().model_copy(update={"scope": scope})
    store.publish(
        scope, store.begin_run(scope, "staging"), [sample("10")], [[1, 0]], "fixture"
    )
    with store.session(scope) as conn:
        assert store.active(conn, scope)["product_count"] == 1
    # Only a synthetic, transaction-local fixture is modified.
    owner.execute(damage + " WHERE tenant_id=%s AND project_id=%s", (isolated, "one"))
    provider, source = Mock(), Mock()
    monkeypatch.setattr(chat, "session", store.session)
    monkeypatch.setattr(chat, "provider_for", provider)
    monkeypatch.setattr("app.connectors.synnnc.collect", source)
    with pytest.raises(store.InvalidSnapshot):
        chat.ask(project, "vanilla price", "en")
    provider.assert_not_called()
    source.assert_not_called()


def test_answers_during_refresh_use_one_complete_version(isolated, monkeypatch):
    from app.knowledge.ingestion import refresh

    scope = Scope(tenant_id=isolated, project_id="one")
    project = projects.load_project().model_copy(update={"scope": scope})
    model = Mock(identity="fixture")
    model.embed.return_value = [[1, 0]]
    monkeypatch.setattr(chat, "session", store.session)
    monkeypatch.setattr(chat, "provider_for", lambda _: model)
    old = store.begin_run(scope, "staging")
    store.publish(
        scope,
        old,
        [dict(sample("10"), name="Vanilla Original")],
        [[1, 0]],
        model.identity,
    )
    samples = []

    def query():
        response = chat.ask(project, "vanilla price", "en")
        samples.append(
            (
                response["snapshot_id"],
                response["sources"][0]["name"],
                response["answer"].split("₹")[-1],
            )
        )

    def embed_during_refresh(texts):
        query()
        return [[1, 0] for _ in texts]

    encoder = Mock(identity="fixture")
    encoder.embed.side_effect = embed_during_refresh
    batch = CatalogBatch([dict(sample("20"), name="Vanilla New")], Counts(1, 1, 0))
    query()
    refresh(scope, lambda: batch, encoder)
    query()
    with store.session(scope) as conn:
        current = store.active(conn, scope)["snapshot_id"]
    assert current != old
    assert samples == [
        (str(old), "Vanilla Original", "10.00"),
        (str(old), "Vanilla Original", "10.00"),
        (str(current), "Vanilla New", "20.00"),
    ]


def test_legacy_import_preserves_single_vector_and_date(isolated):
    from datetime import UTC, datetime

    scope = Scope(tenant_id=isolated, project_id="one")
    stamp = datetime(2026, 12, 1, tzinfo=UTC)
    run = store.begin_run(scope, "legacy")
    record = dict(sample("12"), description="Legacy product. " * 90)
    store.publish(
        scope, run, [record], [[1, 0]], "fixture", legacy=True, synced_at=stamp
    )
    with store.session(scope) as conn:
        snapshot = store.active(conn, scope)
        assert snapshot["synced_at"] == stamp
        assert snapshot["passage_count"] == 1
        assert (
            store.Index(conn, snapshot).rank([1, 0])[0][0]["description"]
            == record["description"].strip()
        )


def test_retrieval_uses_only_current_enabled_project(isolated, owner, monkeypatch):
    scope = Scope(tenant_id=isolated, project_id="one")
    project = projects.load_project().model_copy(update={"scope": scope})
    model = Mock(identity="fixture")
    model.embed.return_value = [[1, 0]]
    monkeypatch.setattr(chat, "session", store.session)
    monkeypatch.setattr(chat, "provider_for", lambda _: model)
    for tenant, site, price in [
        (isolated + "-b", "one", "75"),
        (isolated, "two", "85"),
        (isolated, "one", "95"),
    ]:
        target = Scope(tenant_id=tenant, project_id=site)
        store.publish(
            target,
            store.begin_run(target, "staging"),
            [sample(price)],
            [[1, 0]],
            model.identity,
        )
    current = store.begin_run(scope, "staging")
    store.publish(
        scope,
        current,
        [dict(sample("10"), pack="50g"), dict(sample("20"), pack="100g", slug="b")],
        [[1, 0], [1, 0]],
        model.identity,
    )
    choices = chat.ask(project, "Vanilla price", "en")
    assert choices["status"] == "clarify"
    assert [s["label"] for s in choices["sources"]] == [
        "Vanilla · 100g",
        "Vanilla · 50g",
    ]
    for slug, pack, amount in [("same", "50g", "10.00"), ("b", "100g", "20.00")]:
        reply = chat.ask(
            project,
            "Vanilla price",
            "en",
            selected_slug=slug,
            selected_snapshot=current,
        )
        assert reply["snapshot_id"] == str(current)
        assert reply["answer"].splitlines() == [
            f"Vanilla · {pack}",
            f"Starting price · ₹{amount}",
            "The catalog gives a starting price only. The exact price for this pack is unconfirmed.",
        ]
        assert reply["citations"][0]["fields"] == ["name", "price", "pack"]
        assert [s["slug"] for s in reply["sources"]] == [slug]
    owner.execute(
        "UPDATE chatbot.projects SET enabled=false WHERE tenant_id=%s AND project_id=%s",
        (isolated, "one"),
    )
    model.embed.reset_mock()
    with pytest.raises(ValueError, match="No catalog"):
        chat.ask(project, "Vanilla price", "en")
    model.embed.assert_not_called()
    model.select.assert_not_called()


def test_answer_switch_retains_prices_and_sources(isolated, monkeypatch):
    from app.providers.ollama import Ollama

    scope = Scope(tenant_id=isolated, project_id="one")
    project = projects.load_project().model_copy(update={"scope": scope})
    monkeypatch.setattr(chat, "session", store.session)
    record = dict(sample("25"), description="Light vanilla sponge.")
    snapshot = store.begin_run(scope, "staging")
    store.publish(scope, snapshot, [record], [[1, 0]], "embeddinggemma:" + "a" * 64)
    selected = []

    def local(method, path, **kwargs):
        if (method, path) == ("GET", "tags"):
            return {
                "models": [
                    {"name": "embeddinggemma:latest", "digest": "a" * 64},
                    {"name": "llama3.2:latest", "digest": "b" * 64},
                    {"name": "qwen3:4b", "digest": "c" * 64},
                ]
            }
        name = kwargs["json"]["model"]
        if (method, path) == ("POST", "embed"):
            return {"model": name, "embeddings": [[1, 0]]}
        assert (method, path) == ("POST", "chat")
        selected.append(name)
        return {"model": name, "done": True, "message": {"content": '{"index":0}'}}

    monkeypatch.setattr(Ollama, "request", staticmethod(local))
    prices = []
    for name in ["llama3.2", "qwen3:4b"]:
        monkeypatch.setenv("CHAT_MODEL", name)
        profile = projects.runtime_model(project)
        prices.append(chat.ask(profile, "Vanilla price", "en"))
        details = chat.ask(profile, "Vanilla details", "en")
        assert details["answer"].endswith(record["description"])
    # Each ask uses the selected model twice: a rewrite attempt for the price
    # reply (this fake returns an index, so it is rejected) and a description pick.
    assert selected == ["llama3.2"] * 2 + ["qwen3:4b"] * 2
    assert prices[0] == prices[1] and prices[0]["wording"] == "catalog_fields"
    assert prices[0]["answer"].endswith("₹25.00")
    assert prices[0]["citations"][0]["snapshot_id"] == str(snapshot)
    assert len(store.recent_runs(scope)) == 1


def test_offline_reindex_recovers_search(isolated, monkeypatch):
    from app.knowledge.ingestion import reindex
    from app.providers import ReindexRequired

    scope = Scope(tenant_id=isolated, project_id="one")
    project = projects.load_project().model_copy(update={"scope": scope})
    monkeypatch.setattr(chat, "session", store.session)
    old = store.begin_run(scope, "staging")
    store.publish(scope, old, [sample("25")], [[1, 0]], "embeddinggemma:" + "a" * 64)
    with store.session(scope) as conn:
        base = store.active(conn, scope)
    model = Mock(identity="ollama/embedding/embeddinggemma:latest@" + "b" * 64)
    model.embed.return_value = [[0, 1, 0]]
    monkeypatch.setattr(chat, "provider_for", lambda _: model)
    with pytest.raises(ReindexRequired):
        chat.ask(project, "Vanilla price", "en")
    model.embed.assert_not_called()
    new = reindex(scope, model)
    assert new and new != old
    reply = chat.ask(project, "Vanilla price", "en")
    assert reply["snapshot_id"] == str(new)
    assert reply["synced_at"] == base["synced_at"].isoformat()
    assert reply["answer"].endswith("₹25.00")
    assert reindex(scope, model) is None
    assert [r["source"] for r in store.recent_runs(scope)] == ["reindex", "staging"]
    model.select.assert_not_called()


@pytest.mark.parametrize("race", [False, True])
def test_reindex_preserves_active_snapshot_on_failure(isolated, race, monkeypatch):
    from app.knowledge.ingestion import SyncFailure, reindex

    scope = Scope(tenant_id=isolated, project_id="one")
    base = store.begin_run(scope, "staging")
    store.publish(scope, base, [sample("25")], [[1, 0]], "old")
    expected = base

    def embed(_):
        if not race:
            raise ValueError("invalid embedding")
        return [[0, 1]]

    def begin(target, source):
        # A new import wins between reading the base and starting the rebuild.
        nonlocal expected
        if race:
            expected = original_begin(target, "staging")
            store.publish(target, expected, [sample("30")], [[1, 0]], "old")
        return original_begin(target, source)

    original_begin = store.begin_run
    model = Mock(identity="new")
    model.embed.side_effect = embed
    monkeypatch.setattr(store, "begin_run", begin)
    with pytest.raises(SyncFailure):
        reindex(scope, model)
    with store.session(scope) as conn:
        assert store.active(conn, scope)["snapshot_id"] == expected
    report = store.recent_runs(scope)[0]
    assert report["source"] == "reindex" and report["status"] == "failed"
    assert report["failure_code"] == ("publish" if race else "embed")


@pytest.mark.parametrize("importer", [True, False])
def test_runtime_login_permissions(importer):
    with database.connect(importer=importer) as conn:
        database.verify_role(conn, importer=importer)
        with pytest.raises(ValueError):
            database.verify_role(conn, importer=not importer)
        database.set_scope(conn, "winkies", "winkies")
        # No application filter. Check identifiers only, never print product data.
        rows = conn.execute(
            """SELECT DISTINCT tenant_id,project_id FROM chatbot.products"""
        ).fetchall()
        assert all(r == {"tenant_id": "winkies", "project_id": "winkies"} for r in rows)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            if importer:
                conn.execute(
                    """INSERT INTO chatbot.sync_runs (tenant_id,project_id,run_id,source)
                             VALUES ('foreign','other',%s,'staging')""",
                    (uuid4(),),
                )
            else:
                conn.execute("UPDATE chatbot.products SET price=price WHERE false")
        conn.rollback()


@pytest.mark.parametrize("rollback", [False, True])
@pytest.mark.parametrize("importer", [False, True])
def test_one_connection_first_scope_then_none_then_second(rollback, importer):
    role = "chatbot_importer" if importer else "chatbot_reader"

    def enter(conn):
        conn.execute(
            "SET LOCAL ROLE chatbot_importer"
            if importer
            else "SET LOCAL ROLE chatbot_reader"
        )
        database.verify_role(conn, importer=importer)

    def visible(conn):
        return conn.execute(
            "SELECT tenant_id,project_id FROM chatbot.projects"
        ).fetchall()

    with psycopg.connect(
        user=pwd.getpwuid(os.getuid()).pw_name, **database.connection_options()
    ) as conn:
        # A is read-only. The second scope and membership exist only inside
        # the final rollback transaction on this same physical connection.
        with conn.transaction(force_rollback=rollback):
            conn.execute("SET TRANSACTION READ ONLY")
            enter(conn)
            database.set_scope(conn, "winkies", "winkies")
            assert visible(conn) == [{"tenant_id": "winkies", "project_id": "winkies"}]
        with conn.transaction():
            enter(conn)
            assert visible(conn) == []
            assert not conn.execute("SELECT 1 FROM chatbot.passages").fetchall()
        with conn.transaction(force_rollback=True):
            tenant = "fixture-" + uuid4().hex
            conn.execute("INSERT INTO chatbot.tenants VALUES (%s,'Fixture')", (tenant,))
            conn.execute(
                """INSERT INTO chatbot.projects(tenant_id,project_id,name,enabled)
                         VALUES(%s,'two','Fixture',true)""",
                (tenant,),
            )
            conn.execute(
                "INSERT INTO chatbot.project_access VALUES(%s,%s,'two')", (role, tenant)
            )
            enter(conn)
            assert visible(conn) == []
            database.set_scope(conn, tenant, "two")
            assert visible(conn) == [{"tenant_id": tenant, "project_id": "two"}]


def test_blocked_content_keeps_snapshot_and_scoped_diagnostic(isolated):
    from app.knowledge.ingestion import SyncFailure, refresh, reindex

    scope = Scope(tenant_id=isolated, project_id="one")
    first = store.begin_run(scope, "staging")
    store.publish(
        scope,
        first,
        [dict(sample("12"), description="Light sponge.")],
        [[1, 0]],
        "fixture",
    )
    model = Mock(identity="fixture")
    batch = CatalogBatch(
        [dict(sample("20"), description="marker@example.invalid")], Counts(1, 1, 0)
    )
    with pytest.raises(SyncFailure, match="collect/blocked_content"):
        refresh(scope, lambda: batch, model)
    model.embed.assert_not_called()
    report = store.recent_runs(scope)
    assert report[0]["failure_reason"] == "blocked_content" and "marker" not in str(
        report
    )
    assert not store.recent_runs(Scope(tenant_id=isolated, project_id="two"))
    with store.session(scope) as conn:
        snapshot = store.active(conn, scope)
        assert snapshot["snapshot_id"] == first
        assert "marker" not in str(store.Index(conn, snapshot).products)
    model.embed.return_value = [[1, 0]]
    narrowed = reindex(scope, model, allowed_fields=["price"])
    assert narrowed and narrowed != first
    model.embed.assert_called_once_with(["Vanilla"])
    with store.session(scope) as conn:
        snapshot = store.active(conn, scope)
        assert store.Index(conn, snapshot).products["same"]["description"] == ""


def test_publication_rechecks_changed_field_permissions(isolated, owner):
    from app.knowledge.ingestion import SyncFailure, refresh

    scope = Scope(tenant_id=isolated, project_id="one")

    def restrict(_):
        owner.execute(
            """UPDATE chatbot.projects SET profile='{"allowed_fields":["price"]}'::jsonb
                      WHERE tenant_id=%s AND project_id=%s""",
            (isolated, "one"),
        )
        return [[1, 0]]

    model = Mock(identity="fixture")
    model.embed.side_effect = restrict
    batch = CatalogBatch(
        [dict(sample("10"), description="Previously enabled.")], Counts(1, 1, 0)
    )
    with pytest.raises(SyncFailure, match="publish/blocked_content"):
        refresh(scope, lambda: batch, model)
    with store.session(scope) as conn:
        assert store.active(conn, scope) is None
    assert store.recent_runs(scope)[0]["failure_reason"] == "blocked_content"


def test_operator_status_preserves_success_after_later_failures(isolated):
    from datetime import UTC, datetime

    from app import status

    scope = Scope(tenant_id=isolated, project_id="one")
    project = projects.load_project().model_copy(update={"scope": scope})
    first = store.begin_run(scope, "staging")
    stamp = datetime(2026, 1, 1, tzinfo=UTC)
    store.publish(scope, first, [sample("10")], [[1, 0]], "fixture", synced_at=stamp)
    for _ in range(11):
        store.fail_run(
            scope, store.begin_run(scope, "staging"), "collect", reason="timeout"
        )
    other = Scope(tenant_id=isolated + "-b", project_id="one")
    store.fail_run(
        other, store.begin_run(other, "staging"), "collect", reason="blocked_content"
    )
    with store.session(scope, importer=True) as conn:
        active, snapshot = status.catalog(conn, scope, datetime(2026, 1, 2, tzinfo=UTC))
        runs = status.history(conn, scope)
    report = status.summarize(
        project, active, runs, {"search": "ready", "answer": "ready"}
    )
    assert snapshot["snapshot_id"] == first
    assert report["search_usable"] and report["state"] == "degraded"
    assert active["products"] == active["passages"] == 1 and active["age_hours"] == 24
    assert active["source_date"] == stamp.isoformat()
    assert report["last_success"]["status"] == "published"
    assert report["last_attempt"]["reason"] == "timeout"
    assert report["last_success"]["finished_at"] <= report["last_attempt"]["started_at"]
    assert "blocked_content" not in str(report) and other.tenant_id not in str(report)
    store.fail_run(
        scope, store.begin_run(scope, "reindex"), "embed", reason="embedding"
    )
    with store.session(scope, importer=True) as conn:
        runs = status.history(conn, scope)
        assert runs["last_attempt"]["reason"] == "timeout"
        assert runs["last_reindex"]["reason"] == "embedding"


def test_status_inspection_transaction_is_read_only():
    with database.session(projects.WINKIES, importer=True, inspect=True) as conn:
        assert (
            conn.execute("SHOW transaction_read_only").fetchone()[
                "transaction_read_only"
            ]
            == "on"
        )
        assert (
            conn.execute("SHOW transaction_isolation").fetchone()[
                "transaction_isolation"
            ]
            == "repeatable read"
        )


def test_public_sections_share_catalog_scope_integrity_and_reindex(isolated, owner):
    from app.knowledge.ingestion import refresh, reindex
    from app.knowledge.sections import Section

    scope = Scope(tenant_id=isolated, project_id="one")
    model = Mock(identity="v1")
    model.embed.side_effect = lambda texts: [[1, 0] for _ in texts]
    section = Section(slug="about-us", title="History", body="Started in 2014.")
    batch = CatalogBatch([sample("20")], Counts(1, 1, 0), (section,))
    refresh(scope, lambda: batch, model)
    model.identity = "v2"
    reindex(scope, model)
    with store.session(scope) as conn:
        index = store.Index(conn, store.active(conn, scope))
        assert index.sections() == [section]
        assert index.rank_sections([1, 0], ["about-us"]) == [(section, 1.0, 0)]
        assert index.rank_sections([1, 0], ["faqs"]) == []
    with store.session(Scope(tenant_id=isolated, project_id="two")) as conn:
        assert not conn.execute("SELECT * FROM chatbot.sections").fetchall()
    owner.execute(
        "UPDATE chatbot.sections SET body='tampered' WHERE tenant_id=%s AND project_id=%s",
        (isolated, "one"),
    )
    with store.session(scope) as conn, pytest.raises(store.InvalidSnapshot):
        store.active(conn, scope)


def test_removed_page_and_failed_publication(isolated):
    from app.knowledge.ingestion import SyncFailure, refresh
    from app.knowledge.sections import Section

    scope = Scope(tenant_id=isolated, project_id="one")
    model = Mock(identity="v1")
    model.embed.side_effect = lambda texts: [[1, 0] for _ in texts]
    faq = Section(slug="faqs", title="Where?", body="At the bakery.")
    batch = CatalogBatch([sample("20")], Counts(1, 1, 0), (faq,))
    refresh(scope, lambda: batch, model)
    model.embed.side_effect = lambda texts: [[1, 0], [1, 2, 3]]
    with pytest.raises(SyncFailure):
        refresh(scope, lambda: batch, model)
    with store.session(scope) as conn:
        idx = store.Index(conn, store.active(conn, scope))
        assert idx.sections() == [faq]
    model.embed.side_effect = lambda texts: [[1, 0] for _ in texts]
    refresh(scope, lambda: CatalogBatch(batch.products, batch.counts), model)
    with store.session(scope) as conn:
        current = store.Index(conn, store.active(conn, scope))
        assert current.snapshot_id != idx.snapshot_id
        assert (
            current.sections() == [] and current.rank_sections([1, 0], ["faqs"]) == []
        )
