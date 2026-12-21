"""Offline checks for normalization, passage boundaries and safe recovery."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app import store
from app.connectors import CatalogBatch, Counts
from app.connectors.synnnc import clean
from app.knowledge import __main__ as inspect_catalog
from app.knowledge.ingestion import SyncFailure, refresh
from app.knowledge.passages import MAX_CHARS, excerpt, split
from app.projects import WINKIES


def product(text):
    return dict(slug="cake", name="Cake", description=text, price="12.50", pack="50 g")


def test_preserve_formatted_facts():
    raw = (
        "<p>Offer <b>not</b> available.</p><p>50&nbsp;g costs ₹<span>12</span>.50.</p>"
    )
    text = clean(raw)
    assert text == "Offer not available. 50 g costs ₹12.50."
    item = product(text)
    (part,) = split(item)
    assert part.document(item) == "Cake 50 g " + text
    with pytest.raises(ValueError):
        part.document(dict(item, slug="another"))


@pytest.mark.parametrize(
    "text",
    [
        "",
        "a" * 1700,
        "single word. " * 1000,
        "वनीला केक है। " * 200,
        "A" * (MAX_CHARS - 5) + " not available for ₹12.50.",
    ],
)
def test_preserve_source_offsets_and_sentences(text):
    item = product(text)
    parts = list(split(item))
    assert parts and [p.ordinal for p in parts] == list(range(len(parts)))
    assert all(p.slug == "cake" and p.end - p.start <= MAX_CHARS for p in parts)
    assert "".join(text[p.start : p.end] for p in parts) == text
    if "not available" in text:
        assert "not available" in excerpt(text, parts[-1].start, parts[-1].end)
    (legacy,) = split(item, legacy=True)
    assert (legacy.start, legacy.end) == (0, len(text))


def test_incomplete_second_embedding_batch_fails_before_publish(monkeypatch):
    batch = CatalogBatch([product("Cake. " * 264)], Counts(1, 1, 0))
    model = Mock(identity="model")
    model.embed.side_effect = [[[1, 0]] * 32, []]
    publish = Mock()
    monkeypatch.setattr(store, "begin_run", Mock(return_value=1))
    monkeypatch.setattr(store, "fail_run", Mock())
    monkeypatch.setattr(store, "publish", publish)
    with pytest.raises(SyncFailure, match="embed/embedding"):
        refresh(WINKIES, lambda: batch, model)
    assert model.embed.call_count == 2
    publish.assert_not_called()


@pytest.mark.parametrize("invalid", [False, True])
def test_inspection_gives_operator_guidance(invalid, monkeypatch):
    monkeypatch.setattr(
        inspect_catalog,
        "current_profile",
        lambda: SimpleNamespace(project=SimpleNamespace(scope=WINKIES)),
    )
    monkeypatch.setattr(inspect_catalog, "session", nullcontext)
    monkeypatch.setattr(
        store,
        "active",
        Mock(return_value=None, side_effect=store.InvalidSnapshot if invalid else None),
    )
    with pytest.raises(
        SystemExit, match="Restore a verified" if invalid else "Setup required"
    ):
        inspect_catalog.main()
