"""Model checks are offline. Only a fake loopback transport is used."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from app import models
from app.projects import load_project, runtime_model
from app.provider import compatible, provider_for
from app.providers import ModelUnavailable

PILOT = load_project()
TAG = {"name": "embeddinggemma:latest", "digest": "a" * 64}
CHAT = {"name": "llama3.2:latest", "digest": "b" * 64}
TAGS = {"models": [TAG, CHAT]}
VERSION = "ollama/embedding/embeddinggemma:latest@" + "a" * 64


@pytest.mark.parametrize(
    "change",
    [
        {"provider": "remote"},
        {"chat": "llama3.2:cloud"},
        {"embedding": "llama3.2"},
        {"chat": "embeddinggemma"},
        {"endpoint": "https://invalid.example"},
    ],
)
def test_unvalidated_config_cannot_infer(change, monkeypatch):
    network = Mock()
    monkeypatch.setattr(httpx, "request", network)
    with pytest.raises(ValueError):
        provider_for(PILOT.models.model_copy(update=change))
    network.assert_not_called()


@pytest.mark.parametrize(
    "tags",
    [
        [],
        [TAG, TAG],
        [dict(TAG, remote_model="x")],
        [dict(TAG, digest="")],
        [dict(TAG, model="other")],
        [None],
        None,
    ],
)
def test_invalid_local_installation_stops_before_inference(tags, monkeypatch):
    provider = provider_for(PILOT.models)
    request = Mock(return_value={"models": tags})
    monkeypatch.setattr(provider, "request", request)
    with pytest.raises(ModelUnavailable):
        provider.embed(["example"])
    request.assert_called_once_with("GET", "tags")


@pytest.mark.parametrize(
    ("vectors", "inputs"),
    [
        ([], 1),
        (None, 1),
        ([[1], [1]], 1),
        ([[False]], 1),
        ([[0, 0]], 1),
        ([[float("nan")]], 1),
        ([[float("inf")]], 1),
        ([[1, "1"]], 1),
        ([[]], 1),
        ([[1], [1, 2]], 2),
    ],
)
def test_invalid_vectors(vectors, inputs, monkeypatch):
    provider = provider_for(PILOT.models)
    monkeypatch.setattr(provider, "_infer", lambda *_: {"embeddings": vectors})
    with pytest.raises(ModelUnavailable):
        provider.embed(["a"] * inputs)


@pytest.mark.parametrize(
    "failure",
    ["timeout", "redirect", "bad_json", "wrong_model", "changed_digest", "incomplete"],
)
def test_no_external_retry_or_fallback(monkeypatch, failure):
    paths = []

    def request(method, url, **kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        assert url.startswith("http://127.0.0.1:11434/api/")
        req = httpx.Request(method, url)
        paths.append((method, req.url.path))
        if method == "GET":
            tags = TAGS
            if len(paths) > 1 and failure == "changed_digest":
                tags = {"models": [dict(CHAT, digest="c" * 64)]}
            return httpx.Response(200, request=req, json=tags)
        assert kwargs["json"]["model"] == "llama3.2"
        if failure == "timeout":
            raise httpx.ReadTimeout("private error")
        if failure == "redirect":
            return httpx.Response(
                302, request=req, headers={"Location": "https://invalid.example"}
            )
        if failure == "bad_json":
            return httpx.Response(200, request=req, content=b"not json")
        return httpx.Response(
            200,
            request=req,
            json={
                "message": {"content": '{"index":0}'},
                "done": failure != "incomplete",
                "model": "other" if failure == "wrong_model" else "llama3.2",
            },
        )

    monkeypatch.setattr(httpx, "request", request)
    with pytest.raises(ModelUnavailable):
        provider_for(PILOT.models).select("Vanilla details", ["Vanilla cake."])
    assert paths[:2] == [("GET", "/api/tags"), ("POST", "/api/chat")]
    assert paths[2:] in ([], [("GET", "/api/tags")])


def test_changed_tag_after_search_check_blocks_embedding(monkeypatch):
    provider = provider_for(PILOT.models)
    request = Mock(side_effect=[TAGS, {"models": [dict(TAG, digest="b" * 64)]}])
    monkeypatch.setattr(provider, "request", request)
    assert compatible("embeddinggemma:" + "a" * 64, provider.identity)
    assert not compatible("embeddinggemma:" + "b" * 64, VERSION)
    assert not compatible(VERSION.replace("embedding/", "answer/"), VERSION)
    with pytest.raises(ModelUnavailable):
        provider.embed(["example"])
    assert [call.args for call in request.call_args_list] == [("GET", "tags")] * 2


def test_read_only_diagnostics(monkeypatch, capsys):
    monkeypatch.setenv("CHAT_MODEL", "qwen3:4b")
    project = runtime_model(PILOT)
    provider = provider_for(project.models)
    request = Mock(return_value=TAGS)
    monkeypatch.setattr(provider, "request", request)
    monkeypatch.setattr(models, "provider_for", lambda _: provider)
    monkeypatch.setattr(
        models, "current_profile", lambda **_: SimpleNamespace(project=project)
    )
    monkeypatch.setattr(models.store, "session", nullcontext)
    monkeypatch.setattr(models.store, "active", lambda *_: {"embedding_model": "old"})
    rebuild = Mock()
    monkeypatch.setattr(models, "reindex", rebuild)
    with pytest.raises(SystemExit) as exc:
        models.main([])
    assert exc.value.code == 1
    output = capsys.readouterr().out
    assert "qwen3:4b unavailable" in output and "app.models --reindex" in output
    assert all(call.args == ("GET", "tags") for call in request.call_args_list)
    rebuild.assert_not_called()
    models.main(["--reindex"])
    rebuild.assert_called_once_with(
        project.scope, provider, allowed_fields=project.allowed_fields
    )


def test_valid_abstention_is_not_a_model_error(monkeypatch):
    provider = provider_for(PILOT.models)
    monkeypatch.setattr(
        provider,
        "_infer",
        lambda *_: {"done": True, "message": {"content": '{"index":-1}'}},
    )
    assert provider.select("Vanilla details", ["Light sponge."]) == -1
