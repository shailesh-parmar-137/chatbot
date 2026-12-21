"""Exercise catalog discovery and variant evidence without a business connection."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest

from app.chat import answer
from app.connectors.synnnc import collect, normalize
from app.projects import load_project
from app.rag.answers import verify_citations

PROJECT = load_project()


def product(slug, name, price=None, pack=None, description=""):
    return dict(
        slug=slug,
        name=name,
        status="active",
        min_price=price,
        weight_pack=pack,
        description=description,
    )


def catalog(records):
    return SimpleNamespace(
        scope=PROJECT.scope,
        snapshot_id=uuid4(),
        synced_at="2026-12-20T00:00:00+00:00",
        products={p["slug"]: p for p in records},
        rank=lambda _: [(p, 0.9) for p in records],
    )


@pytest.fixture
def model():
    provider = Mock()
    provider.embed.return_value = [[1, 0]]
    provider.select.return_value = 0
    return provider


def ask(question, index, model, slug=None):
    result = answer(question, index, model, project=PROJECT, selected_slug=slug)
    verify_citations(result, index, PROJECT)
    return result


@pytest.mark.parametrize(
    "question",
    ["Show Swiss rolls", "Swiss roll ke flavours dikhao", "स्विस रोल दिखाओ"],
)
def test_discovery_includes_family_and_variants_only(question, model):
    rows = [
        product("base", "Swiss Roll", 20),
        product("mini", "Mini Swiss Roll", 10, "25 g"),
        product("berry", "Berry Swiss Roll", 30),
        dict(product("hidden", "Hidden Swiss Roll"), status="inactive"),
        product("cake", "Berry Cake", 99),
    ]
    details = []

    def respond(request):
        assert request.method == "GET"
        if request.url.path.endswith("/get-products"):
            data = dict(data=rows, current_page=1, last_page=1, total=len(rows))
        else:
            slug = request.url.params["slug"]
            details.append(slug)
            data = next(p for p in rows if p["slug"] == slug)
        return httpx.Response(200, json={"data": data})

    batch = collect(httpx.MockTransport(respond))
    assert details == ["base", "mini", "berry", "cake"]
    index = catalog(batch.products)
    result = ask(question, index, model)
    assert result["status"] == "answered"
    assert [s["slug"] for s in result["sources"]] == ["base", "mini", "berry"]
    assert result["answer"].splitlines()[1:] == [
        "• Swiss Roll",
        "• Mini Swiss Roll · 25 g",
        "• Berry Swiss Roll",
    ]
    assert [c["fields"] for c in result["citations"]] == [
        ["name"],
        ["name", "pack"],
        ["name"],
    ]
    assert ask(question, index, model, "cake")["status"] == "unavailable"
    assert ask(question, index, model, "hidden")["status"] == "unavailable"
    only = ask("Show Berry Swiss rolls", index, model)
    assert only["status"] == "answered"
    assert [s["slug"] for s in only["sources"]] == ["berry"]
    assert "₹20.00" in ask("Show Swiss Roll price", index, model)["answer"]
    model.select.assert_not_called()


@pytest.mark.parametrize(
    "price,expected",
    [
        (150, "Starting price · ₹150.00"),
        (0, "Starting price · ₹0.00"),
        (None, "Starting price unavailable."),
    ],
)
def test_normalized_minimum_or_absent_price(model, price, expected):
    row = product("fruit", "Fruit Cake", price)
    index = catalog([normalize(row, row)])
    result = ask("Fruit price", index, model)
    assert result["answer"].splitlines()[-1] == expected
    if price is None:
        assert result["status"] == "unavailable"
        assert result["missing_fields"] == ["price"] and not result["sources"]
    else:
        assert result["status"] == "answered"
        assert result["citations"][0]["fields"] == ["name", "price"]
    model.select.assert_not_called()


@pytest.mark.parametrize(
    "question,note",
    [
        ("Mini 50g price", "exact price for this pack is unconfirmed"),
        ("Mini 0.05 kg ki price", "exact price confirm nahi hai"),
        ("Mini ५० ग्राम की कीमत", "सटीक कीमत की पुष्टि नहीं हुई"),
    ],
)
def test_explicit_size_cites_pack_without_promising_its_price(model, question, note):
    row = product("mini", "Mini Roll", 45, "50 GM")
    index = catalog([normalize(row, row)])
    result = ask(question, index, model)
    assert result["status"] == "answered"
    assert all(term in result["answer"] for term in ["50 GM", "₹45.00", note])
    assert result["citations"][0]["fields"] == ["name", "price", "pack"]
    model.select.assert_not_called()


@pytest.mark.parametrize(
    "question",
    [
        "Is Veg Fruit Cake eggless?",
        "Veg Fruit Cake ingredients",
        "Fruit Cake veg hai?",
        "Is Veg Fruit Cake available?",
        "Veg Fruit Cake 100g price",
    ],
)
def test_no_claims_from_a_name_or_description(model, question):
    row = product(
        "veg", "Veg Fruit Cake", 45, description="Fruit sponge in 100g packs."
    )
    index = catalog([normalize(row, row)])
    result = ask(question, index, model)
    assert result["status"] == "unavailable" and not result["sources"]
    model.embed.assert_not_called()
    model.select.assert_not_called()


def test_named_product_can_be_described_without_inferred_pack_or_claims(model):
    row = product(
        "veg", "Veg Fruit Cake", 45, description="Fruit sponge in 100g packs."
    )
    index = catalog([normalize(row, row)])
    details = ask("Tell me about Veg Fruit Cake", index, model)
    assert details["answer"] == "Veg Fruit Cake\nFruit sponge in 100g packs."
    assert details["citations"][0]["fields"] == ["name", "description"]
    partial = ask("Veg Fruit Cake price and pack", index, model)
    assert partial["missing_fields"] == ["pack"]
    assert "100g" not in partial["answer"] and "₹45.00" in partial["answer"]
    assert partial["citations"][0]["fields"] == ["name", "price"]


@pytest.mark.parametrize(
    "question",
    [
        "# Winkies Choco Swiss Roll kitne gram ka hai",
        "How many grams in Winkies Choco Swiss Roll?",
        "Winkies Choco Swiss Roll kitne gm ka hai?",
        "How much does Choco Swiss Roll weigh?",
        "विंकीज चोको स्विस रोल कितने ग्राम का है",
    ],
)
def test_gram_questions_use_active_variant_only(question, model):
    row = product("choco", "Winkies Choco Swiss Roll", 100)
    row["attributes"] = [
        {"attribute_name": "Weight", "attribute_values": ["25GM", "175GM"]}
    ]
    row["variations"] = [
        {
            "status": "inactive",
            "attribute_options": [{"name": "Weight", "value": "25GM"}],
        },
        {
            "status": "active",
            "attribute_options": [{"name": "Weight", "value": "175GM"}],
        },
    ]
    index = catalog([normalize(row, row)])
    result = ask(question, index, model)
    assert "175GM" in result["answer"]
    assert result["citations"][0]["fields"] == ["name", "pack"]
    model.select.assert_not_called()
    row["variations"][0]["status"] = "active"
    assert normalize(row, row)["pack"] == ""


def test_pack_attributes_and_price_typo(model):
    row = product("fruit", "Winkies Tutti Frutti Slice Cake", 73)
    row["attributes"] = [{"attribute_name": "Weight", "attribute_values": ["140"]}]
    record = normalize(row, row)
    assert record["pack"] == "140GM"
    result = ask(
        "# Winkies Tutti Frutti Slice Cake iski prize kya hai", catalog([record]), model
    )
    assert "₹73.00" in result["answer"]
    assert result["citations"][0]["fields"] == ["name", "price"]
