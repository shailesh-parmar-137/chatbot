"""Warm-up is automatic: new, changed and removed products need no manual step."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from app import warm as warmup
from app.chat import ask
from app.projects import load_project
from tests.test_conversation import pilot  # noqa: F401

DESCRIPTION = (
    "Why settle for plain? The Choco Slice features a soft sponge with a cocoa "
    "cream center. Sweet, soft, and undeniably chocolate."
)


class Writer:
    identity = "fixture"

    def __init__(self):
        self.summaries = []
        self.phrases = []

    def embed(self, texts):
        return [[1, 0] for _ in texts]

    def select(self, question, excerpts):
        return 1

    def summarize(self, name, sentences):
        self.summaries.append(name)
        return f"{name} is a soft sponge with a cocoa cream center."

    def phrase(self, facts, language):
        self.phrases.append((facts["name"], language))
        parts = [facts["name"], "has a starting price of"]
        if "starting_price" in facts:
            parts.append(facts["starting_price"])
        if "pack" in facts:
            parts += ["in", facts["pack"]]
        return " ".join(parts) + "."


@pytest.fixture
def setup(pilot, monkeypatch):  # noqa: F811
    writer = Writer()
    for product in pilot.products.values():
        product["description"] = DESCRIPTION
    snapshot = pilot.snapshot | {"embedding_model": "fixture"}
    monkeypatch.setattr(warmup, "session", lambda scope: nullcontext())
    monkeypatch.setattr(warmup.store, "active", lambda *_: snapshot)
    monkeypatch.setattr(warmup.store, "Index", lambda *_: pilot.index)
    monkeypatch.setattr(warmup, "provider_for", lambda _: writer)
    monkeypatch.setattr("app.chat.provider_for", lambda _: writer)
    return SimpleNamespace(pilot=pilot, writer=writer)


def test_warm_up_fills_every_product_without_any_input_file(setup):
    counts = warmup.warm(setup.pilot.project)
    assert counts["products"] == 5 and counts["summaries"] == 5
    # Three field combinations per product. The fake writes Latin text, so the
    # Hindi attempts are correctly rejected by the script check and not cached.
    assert counts["wordings"] == 5 * 3 * 2
    assert len(setup.writer.phrases) == 5 * 3 * len(setup.pilot.project.languages)
    assert sorted(setup.writer.summaries) == sorted(
        p["name"] for p in setup.pilot.products.values()
    )


def test_visitors_then_reuse_the_prepared_wording(setup):
    warmup.warm(setup.pilot.project)
    made = (len(setup.writer.summaries), len(setup.writer.phrases))
    price = ask(setup.pilot.project, "Choco Slice price", "en")
    about = ask(setup.pilot.project, "Tell me about Choco Slice", "en")
    assert price["wording"] == "model_checked"
    assert about["wording"] == "grounded_summary"
    assert (len(setup.writer.summaries), len(setup.writer.phrases)) == made


def test_a_new_changed_or_removed_product_needs_no_manual_step(setup):
    products = setup.pilot.products
    warmup.warm(setup.pilot.project)
    first = len(setup.writer.summaries), len(setup.writer.phrases)
    # Nothing changed: a second pass makes no model call.
    warmup.warm(setup.pilot.project)
    assert (len(setup.writer.summaries), len(setup.writer.phrases)) == first
    # A new product, a changed price and a removed product at the next sync.
    products["f"] = dict(products["a"], slug="f", name="Choco Bar", price="30")
    products["b"]["price"] = "99"
    del products["e"]
    warmup.warm(setup.pilot.project)
    assert setup.writer.summaries[len(setup.writer.summaries) - 1] == "Choco Bar"
    assert len(setup.writer.summaries) == first[0] + 1
    renamed = {name for name, _ in setup.writer.phrases[first[1] :]}
    assert renamed == {"Choco Bar", "Choco Roll"}
    assert "Strawberry Cake" not in renamed


def test_warm_up_stops_when_asked_and_skips_a_mismatched_index(setup, monkeypatch):
    calls = iter([False, False, True])
    counts = warmup.warm(setup.pilot.project, stop=lambda: next(calls, True))
    assert counts["products"] < 5
    monkeypatch.setattr(
        warmup.store,
        "active",
        lambda *_: setup.pilot.snapshot | {"embedding_model": "x"},
    )
    assert warmup.warm(setup.pilot.project) is None


def test_the_real_profile_is_warm_ready():
    project = load_project()
    assert project.languages and "price" in project.allowed_fields
