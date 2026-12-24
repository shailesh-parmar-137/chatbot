"""Synthetic records only. No model or external service is contacted."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.chat import answer
from app.projects import Scope, load_project
from app.provider import provider_for
from app.providers import ModelUnavailable
from app.rag.answers import verify_citations

PROJECT = load_project()


@pytest.fixture
def index():
    product = dict(
        slug="vanilla",
        name="Vanilla Cake",
        price="150.00",
        pack="50 g",
        description="It contains no added sugar. Serve at room temperature.",
    )
    return SimpleNamespace(
        scope=PROJECT.scope,
        snapshot_id=uuid4(),
        synced_at="2026-12-20T10:02:37+00:00",
        products={"vanilla": product},
        rank=lambda _: [(dict(product), 0.95)],
    )


@pytest.fixture
def model():
    model = Mock()
    model.embed.return_value = [[1, 0]]
    model.select.return_value = 0
    return model


@pytest.mark.parametrize(
    "question,expected,fields",
    [
        ("Vanilla price", ["Starting price · ₹150.00"], ["price"]),
        ("Vanilla pack", ["Pack · 50 g"], ["pack"]),
        ("Vanilla details", ["It contains no added sugar."], ["description"]),
        (
            "वनीला की कीमत और वजन",
            ["शुरुआती कीमत · ₹150.00", "पैक · 50 g"],
            ["price", "pack"],
        ),
        (
            "Vanilla ki price aur details",
            ["Shuruaati price · ₹150.00", "It contains no added sugar."],
            ["price", "description"],
        ),
    ],
)
def test_claims_are_traceable(index, model, question, expected, fields):
    result = answer(question, index, model, project=PROJECT)
    assert result["status"] == "answered"
    assert result["answer"].splitlines() == ["Vanilla Cake", *expected]
    assert result["missing_fields"] == []
    assert result["citations"] == [
        dict(
            source="Winkies · Staging catalog",
            project_id="winkies",
            snapshot_id=str(index.snapshot_id),
            synced_at=index.synced_at,
            name="Vanilla Cake",
            slug="vanilla",
            fields=["name", *fields],
        )
    ]
    verify_citations(result, index, PROJECT)
    assert model.select.call_count == int("description" in fields)


@pytest.mark.parametrize(
    "question,gap",
    [
        ("Vanilla price and weight", "Pack size unavailable."),
        ("वनीला की कीमत और वजन", "पैक का साइज़ उपलब्ध नहीं है।"),
        ("Vanilla ki price aur pack", "Pack size nahi mila."),
    ],
)
def test_partial_answer_cites_only_known_fields(index, model, question, gap):
    index.products["vanilla"]["pack"] = ""
    result = answer(question, index, model, project=PROJECT)
    assert result["status"] == "answered" and "₹150.00" in result["answer"]
    assert result["answer"].endswith(gap)
    assert result["missing_fields"] == ["pack"]
    assert result["citations"][0]["fields"] == ["name", "price"]
    model.select.assert_not_called()


@pytest.mark.parametrize(
    "failure",
    [
        "missing",
        "weak",
        "unknown",
        "unrelated",
        "price",
        "clipped",
        "foreign",
        "commercial",
        "conflict",
    ],
)
def test_no_generation_without_support(index, model, failure):
    product = index.products["vanilla"]
    question = "Vanilla details"
    if failure == "missing":
        product["description"] = ""
    if failure == "weak":
        index.rank = lambda _: [(product, 0.01)]
    if failure == "unknown":
        question = "Mango details"
    if failure == "unrelated":
        index.rank = lambda _: [(dict(product, description="A mango dessert."), 1.0)]
    if failure == "clipped":
        index.rank = lambda _: [(dict(product, description="added sugar."), 1.0)]
    if failure == "price":
        question = "Vanilla price"
        index.rank = lambda _: [(dict(product, price="999.00"), 1.0)]
    if failure == "foreign":
        index.scope = Scope(tenant_id="other", project_id="winkies")
    if failure == "commercial":
        product["description"] = "Special price ₹999.00."
    if failure == "conflict":
        index.products["duplicate"] = dict(
            product, slug="duplicate", description="A different recipe."
        )
        index.rank = lambda _: [(p, 1.0) for p in index.products.values()]
    result = answer(question, index, model, project=PROJECT)
    assert result["status"] == ("conflict" if failure == "conflict" else "unavailable")
    assert not result["citations"] and not result["sources"]
    assert "999" not in result["answer"]
    model.select.assert_not_called()


@pytest.mark.parametrize("choice", [-1, 2, False, 0.0, None, "₹999.00", {"index": 0}])
def test_invalid_selection_cannot_create_a_claim(index, model, choice):
    model.select.return_value = choice
    result = answer("Vanilla details", index, model, project=PROJECT)
    assert result["status"] == "unavailable" and not result["citations"]


def test_changed_excerpt_list_cannot_inject_text(index, model):
    def mutate(question, excerpts):
        excerpts[0] = "Invented price ₹999"
        return 0

    model.select.side_effect = mutate
    result = answer("Vanilla details", index, model, project=PROJECT)
    assert result["answer"].endswith("It contains no added sugar.")
    assert "999" not in result["answer"]


@pytest.mark.parametrize(
    "change",
    [
        {"snapshot_id": "old"},
        {"project_id": "foreign"},
        {"synced_at": "yesterday"},
        {"slug": "different"},
        {"fields": ["private"]},
        {"name": "another"},
    ],
)
def test_bad_reference_blocks_release(index, model, change):
    result = answer("Vanilla price", index, model, project=PROJECT)
    result["citations"][0].update(change)
    with pytest.raises(ValueError):
        verify_citations(result, index, PROJECT)


@pytest.mark.parametrize(
    "content",
    [
        "unrelated sentence",
        '{"index":0,"text":"extra"}',
        '{"index":0,"index":1}',
        '{"index":true}',
        '{"index":2}',
        "[0]",
        None,
    ],
)
def test_ollama_output_must_only_contain_one_valid_index(content, monkeypatch):
    provider = provider_for(PROJECT.models)
    monkeypatch.setattr(
        provider,
        "_infer",
        Mock(return_value={"done": True, "message": {"content": content}}),
    )
    with pytest.raises(ModelUnavailable):
        provider.select("Vanilla details", ["An approved sentence."])


def test_stage_label_can_be_dropped_for_live(monkeypatch):
    from app import labels

    assert labels.source("Winkies", "catalog") == "Winkies · Staging catalog"
    monkeypatch.setattr(labels, "STAGE", "")
    assert labels.source("Winkies", "nutrition label") == "Winkies · Nutrition label"
