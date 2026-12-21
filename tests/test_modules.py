"""Contract tests use local doubles and never contact a business service."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app import chat, store
from app.connectors import CatalogBatch, Counts, connector_for
from app.knowledge.ingestion import refresh
from app.projects import Models, Project, Scope, load_project
from app.provider import provider_for

PILOT = load_project()
ITEM = dict(
    name="Vanilla Cake",
    slug="vanilla",
    price="20.00",
    pack="",
    description="Light sponge.",
)


def test_scoped_vocabulary_and_currency():
    other = Project.model_validate(
        PILOT.model_dump()
        | {
            "name": "Example",
            "currency": "€",
            "aliases": {"sponge": "cake"},
            "scope": {"tenant_id": "test", "project_id": "demo"},
            "connector": None,
        }
    )
    model = Mock()
    model.embed.return_value = [[1, 0]]
    idx = SimpleNamespace(
        scope=other.scope,
        snapshot_id=uuid4(),
        synced_at="2026-12-20T00:00:00Z",
        products={"vanilla": ITEM},
        rank=lambda _: [(ITEM, 0.9)],
    )
    assert (
        "€20.00"
        in chat.answer("example sponge price", idx, model, project=other)["answer"]
    )
    idx.scope = PILOT.scope
    assert (
        chat.answer("example sponge price", idx, model, project=PILOT)["status"]
        == "unavailable"
    )
    model.select.assert_not_called()
    with pytest.raises(ValueError):
        connector_for(other)
    with pytest.raises(ValueError):
        connector_for(other.model_copy(update={"connector": PILOT.connector}))


@pytest.mark.parametrize(
    "unsafe",
    [
        {"provider": "cloud"},
        {"chat": "llama3.2:cloud"},
        {"embedding": "unknown"},
        {"endpoint": "https://invalid.example"},
    ],
)
def test_reject_unapproved_models(unsafe):
    with pytest.raises(ValueError):
        Models.model_validate(PILOT.models.model_dump() | unsafe)


def test_local_model_guard(monkeypatch):
    model = provider_for(PILOT.models)
    remote = Mock(
        return_value={
            "models": [{"name": "embeddinggemma:latest", "remote_host": "example"}]
        }
    )
    monkeypatch.setattr(model, "request", remote)
    with pytest.raises(ValueError):
        model.embed(["example"])
    remote.assert_called_once_with("GET", "tags")


@pytest.mark.parametrize("name", ["llama3.2", "qwen3:4b"])
def test_provider_switch_keeps_embedding_identity(name, monkeypatch):
    model = provider_for(
        Models.model_validate(PILOT.models.model_dump() | {"chat": name})
    )
    answer_tag = name if ":" in name else name + ":latest"
    tags = {
        "models": [
            {"name": "embeddinggemma:latest", "digest": "a" * 64},
            {"name": answer_tag, "digest": "b" * 64},
        ]
    }

    def local(method, path, **kwargs):
        if method == "GET" and path == "tags":
            return tags
        assert (method, path) == ("POST", "chat")
        assert kwargs["json"]["model"] == name
        return {"model": name, "done": True, "message": {"content": '{"index":0}'}}

    monkeypatch.setattr(model, "request", local)
    assert model.identity == "ollama/embedding/embeddinggemma:latest@" + "a" * 64
    assert model.answer_identity == f"ollama/answer/{answer_tag}@" + "b" * 64
    assert model.select("vanilla details", ["Light sponge."]) == 0


def test_import_rejects_extra_fields_before_embedding(monkeypatch):
    monkeypatch.setattr(store, "begin_run", lambda scope, source: 1)
    failed = Mock()
    monkeypatch.setattr(store, "fail_run", failed)
    embedder = Mock()
    with pytest.raises(ValueError):
        refresh(
            PILOT.scope,
            lambda: CatalogBatch([dict(ITEM, extra="private")], Counts(1, 1, 0)),
            embedder,
        )
    failed.assert_called_once_with(
        PILOT.scope, 1, "collect", reason="invalid_catalog", counts=None
    )
    embedder.embed.assert_not_called()


def test_changed_snapshot_aborts_answer(monkeypatch):
    snapshot = {"embedding_model": "test"}
    monkeypatch.setattr(chat, "session", nullcontext)
    monkeypatch.setattr(store, "active", Mock(side_effect=[snapshot, None]))
    monkeypatch.setattr(
        chat, "provider_for", lambda _: SimpleNamespace(identity="test")
    )
    monkeypatch.setattr(store, "Index", lambda *_: None)
    monkeypatch.setattr(chat, "answer", lambda *_args, **_kwargs: {"answer": "stale"})
    with pytest.raises(ValueError, match="Snapshot changed"):
        chat.ask(PILOT, "vanilla price", "en")


def test_invalid_scope_rejected():
    with pytest.raises(ValueError):
        Scope(tenant_id="", project_id="example")


@pytest.mark.parametrize(
    "bad",
    [
        {"connector": None},
        {"scope": {"tenant_id": "other", "project_id": "winkies"}},
        {"languages": []},
        {"greeting": " "},
        {"theme": "red;"},
        {"origins": ["http://localhost:8010", "http://localhost:*"]},
        {"origins": ["http://localhost:8010", "http://localhost:70000"]},
        {"origins": ["https://example.org"]},
    ],
)
def test_profile_validation(bad):
    from app.projects import validate_profile

    with pytest.raises(ValueError):
        validate_profile(PILOT.model_dump() | bad, PILOT.scope)


def test_disabled_project_cannot_start_import(monkeypatch):
    from app import import_snapshot, sync
    from app.access import Unavailable

    connector = Mock()
    monkeypatch.setattr(sync, "connector_for", connector)
    monkeypatch.setattr(sync, "current_profile", Mock(side_effect=Unavailable))
    monkeypatch.setattr(
        import_snapshot, "current_profile", Mock(side_effect=Unavailable)
    )
    with pytest.raises(SystemExit) as exc:
        sync.main([])
    assert exc.value.code == 1
    with pytest.raises(Unavailable):
        import_snapshot.main()
    connector.assert_not_called()
