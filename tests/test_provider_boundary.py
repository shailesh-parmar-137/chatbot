"""Spec 024: providers are interchangeable, and a mismatch never produces an answer."""

import json
from unittest.mock import Mock

import pytest

from app import intent, status
from app.chat import ask
from app.intent import Classifier
from app.providers import ModelUnavailable, ReindexRequired
from tests.test_conversation import pilot  # noqa: F401
from tests.test_operations import PROJECT, RUNS

QUESTIONS = [
    "Choco Slice price",
    "Choco Slice weight",
    "Choco Slice price and weight",
    "Show chocolate",
    "Mango cheesecake price",
]


class Alpha:
    """Offline implementation with authored fallback wording only."""

    identity = "fixture"
    answer_identity = "alpha/answer"
    calls = 0

    def embed(self, texts):
        type(self).calls += 1
        return [[1, 0] for _ in texts]

    def select(self, question, excerpts):
        return 0

    def choose_faq(self, question, titles):
        return -1


class Beta(Alpha):
    """A second offline implementation that also words short price replies."""

    answer_identity = "beta/answer"

    def phrase(self, facts, language):
        parts = [facts["name"]]
        if "starting_price" in facts:
            parts.append("has a starting price of " + facts["starting_price"])
        if "pack" in facts:
            parts.append("and comes in " + facts["pack"])
        return " ".join(parts) + "."


def facts(result):
    return {
        key: result[key]
        for key in ("status", "answer", "sources", "citations", "snapshot_id")
    }


def use(pilot, monkeypatch, provider):  # noqa: F811
    monkeypatch.setattr("app.chat.provider_for", lambda _: provider)


def run(pilot):  # noqa: F811
    return [ask(pilot.project, q, "en") for q in QUESTIONS]


def test_two_implementations_give_the_same_facts(pilot, monkeypatch):  # noqa: F811
    use(pilot, monkeypatch, Alpha())
    first = run(pilot)
    use(pilot, monkeypatch, Beta())
    second = run(pilot)
    assert [r["status"] for r in first] == [
        "answered",
        "answered",
        "answered",
        "answered",
        "unavailable",
    ]
    # Sources, permissions, amounts, units and snapshot are identical.
    assert [facts(r) for r in first] == [facts(r) for r in second]
    assert first[0]["wording"] == "catalog_fields"
    assert second[0]["wording"] == "model_checked"
    assert "₹45" in second[0]["reply"] and "35 g" in second[1]["reply"]


def test_changed_digest_blocks_answers_and_rollback_restores_them(
    pilot,  # noqa: F811
    monkeypatch,
):
    use(pilot, monkeypatch, Alpha())
    before = run(pilot)
    drifted = Beta()
    drifted.identity = "ollama/embedding/embeddinggemma:latest@" + "9" * 64
    drifted.embed = Mock(side_effect=AssertionError("mismatched vectors used"))
    drifted.select = Mock(side_effect=AssertionError("answer model used"))
    use(pilot, monkeypatch, drifted)
    for question in QUESTIONS:
        with pytest.raises(ReindexRequired):
            ask(pilot.project, question, "en")
    drifted.embed.assert_not_called()
    drifted.select.assert_not_called()
    # Restoring the prior model choice gives the old answers on the old snapshot.
    use(pilot, monkeypatch, Alpha())
    assert [facts(r) for r in run(pilot)] == [facts(r) for r in before]


def test_transport_failure_has_no_fallback_provider(pilot, monkeypatch):  # noqa: F811
    attempts = []
    broken = Beta()
    broken.embed = Mock(side_effect=ModelUnavailable())

    def choose(_):
        attempts.append(1)
        return broken

    monkeypatch.setattr("app.chat.provider_for", choose)
    # A named product is still answered from the saved catalog, never from another model.
    result = ask(pilot.project, "Choco Slice price", "en")
    assert result["status"] == "answered" and "₹45" in result["answer"]
    # One provider per request, no retry and no second implementation.
    assert attempts == [1]
    use(pilot, monkeypatch, Alpha())
    assert ask(pilot.project, "Choco Slice price", "en")["status"] == "answered"


def artifact(tmp_path, monkeypatch, **change):
    labels = intent.LABELS
    model = Classifier(
        version=1,
        embedding="ollama/embedding/test@" + "a" * 64,
        fingerprint=intent.fingerprint(),
        center=[0.0, 0.0],
        weights={k: [0.0, 0.0] for k in labels},
    ).model_copy(update=change)
    path = tmp_path / "intent-v1.json"
    path.write_text(model.model_dump_json())
    monkeypatch.setattr(intent, "ARTIFACT", path)
    return path, model


def test_intent_state_gives_retrain_guidance(tmp_path, monkeypatch):
    identity = "ollama/embedding/test@" + "a" * 64
    monkeypatch.setattr(intent, "ARTIFACT", tmp_path / "missing.json")
    assert intent.state(identity) == "missing"
    path, _ = artifact(tmp_path, monkeypatch)
    assert intent.state(identity) == "ready"
    assert intent.state(identity.replace("a" * 64, "b" * 64)) == "embedding_changed"
    artifact(tmp_path, monkeypatch, fingerprint="0" * 64)
    assert intent.state(identity) == "dataset_changed"
    path.write_text("{not json")
    assert intent.state(identity) == "invalid"
    for state in ("missing", "invalid", "dataset_changed", "embedding_changed"):
        report = status.summarize(
            PROJECT,
            {"state": "verified"},
            RUNS,
            {"search": "ready", "answer": "ready", "intent": state},
        )
        assert report["state"] == "degraded" and report["search_usable"]
        assert "train_intent" in " ".join(report["next_actions"])
        assert "private" not in json.dumps(report)


def test_stale_classifier_is_never_used_for_a_conversation_turn(pilot):  # noqa: F811
    pilot.model.embedding = "ollama/embedding/old@" + "c" * 64
    result, _ = pilot.turn("₹100 tak chocolate dikhao", "budget")
    assert result["status"] == "unavailable" and not result["sources"]
    pilot.model.classify.assert_not_called()
    pilot.provider.embed.assert_not_called()
