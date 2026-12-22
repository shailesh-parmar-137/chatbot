"""Model wording is shown only when code proves it adds nothing to the facts."""

import pytest

from app.chat import ask
from app.providers import ModelUnavailable
from app.rag.plans import checked_wording
from tests.test_conversation import pilot  # noqa: F401

NAME, PRICE, PACK = "Choco Slice", "₹12.34", "98 g"


@pytest.mark.parametrize(
    "text,language,ok",
    [
        ("Choco Slice ki shuruaati price ₹12.34 hai, pack 98 g ka.", "hinglish", True),
        ("Choco Slice starts at ₹12.34 in a 98 g pack.", "en", True),
        ("Choco Slice की शुरुआती कीमत ₹12.34 है, पैक 98 g का।", "hi", True),
        ("Choco Slice starts at ₹12.35 in a 98 g pack.", "en", False),
        ("Choco Slice costs ₹12.34 for 2 packs of 98 g.", "en", False),
        ("Choco Slice at ₹12.34, 98 g, is in stock now.", "en", False),
        ("Choco Slice at ₹12.34, 98 g, is eggless.", "en", False),
        ("Choco Slice at ₹12.34, 98 g, with free delivery.", "en", False),
        ("Choco Slice ₹12.34 ₹12.34 and 98 g are listed.", "en", False),
        ("Choco Slice at ₹12.34 in 98 g, see https://x.example", "en", False),
        ("Choco Slice ₹12.34 आपके लिए 98 g है।", "en", False),
        ("Choco Slice at ₹12.34 in a 98 g pack.", "hi", False),
        ("Slice at ₹12.34 in a 98 g pack.", "en", False),
        ("Choco Slice costs ₹12.34 in a 98 g pack.", "en", False),
        ("Choco Slice has a starting price of ₹12.34 per pack, 98 g.", "en", False),
        (
            "Choco Slice has a starting price of ₹12.34, but no pack is listed.",
            "en",
            False,
        ),
        ("", "en", False),
    ],
)
def test_checked_wording(text, language, ok):
    assert (checked_wording(text, NAME, PRICE, PACK, language) is not None) is ok


def test_name_digits_and_words_are_not_flagged():
    name = "Fresh Cake 2in1"
    text = f"{name} has a starting price of ₹50.00."
    assert checked_wording(text, name, "₹50.00", None, "en") == text


def drive(pilot, outcome):  # noqa: F811
    if isinstance(outcome, Exception):
        pilot.provider.phrase.side_effect = outcome
    else:
        pilot.provider.phrase.return_value = outcome
    pilot.products["a"].update(price="12.34", pack="98 g")
    return ask(pilot.project, "Choco Slice price", "en")


def test_good_model_text_is_used_and_labelled(pilot):  # noqa: F811
    result = drive(pilot, "Choco Slice starts at " + pilot.project.currency + "12.34.")
    assert result["wording"] == "model_checked"
    assert result["reply"].startswith("Choco Slice starts at")
    assert result["answer"].startswith("Choco Slice")
    assert result["citations"][0]["fields"] == ["name", "price"]


@pytest.mark.parametrize(
    "outcome",
    [
        "Choco Slice starts at 99.00.",
        "Choco Slice is in stock for 12.34.",
        ModelUnavailable(),
        ValueError(),
        None,
    ],
)
def test_bad_model_text_keeps_authored_sentence(pilot, outcome):  # noqa: F811
    result = drive(pilot, outcome)
    assert result["wording"] == "catalog_fields"
    assert pilot.project.currency + "12.34" in result["reply"]


def test_provider_without_phrase_keeps_authored_sentence(pilot):  # noqa: F811
    del pilot.provider.phrase
    pilot.products["a"].update(price="12.34", pack="98 g")
    assert ask(pilot.project, "Choco Slice price", "en")["wording"] == "catalog_fields"


def test_both_fields_still_carry_the_pack_price_note(pilot):  # noqa: F811
    c = pilot.project.currency
    pilot.provider.phrase.return_value = (
        f"Choco Slice has a starting price of {c}12.34 in a 98 g pack."
    )
    pilot.products["a"].update(price="12.34", pack="98 g")
    result = ask(pilot.project, "Choco Slice price and weight", "en")
    assert result["wording"] == "model_checked"
    assert result["reply"].endswith("The exact price for this pack is unconfirmed.")


@pytest.mark.parametrize(
    "question,expected",
    [
        ("sabse sasta cake konsa hai", "₹110"),
        ("Sabse sasta cake kya hai?", "₹110"),
        ("which is the cheapest cake", "₹110"),
        ("सबसे सस्ता केक कौन सा है", "₹110"),
        ("sabse sasta roll konsa hai", "₹65"),
        ("sabse sasta kya hai", "₹45"),
    ],
)
def test_plain_cheapest_wording_needs_no_classifier_confidence(
    pilot,  # noqa: F811
    question,
    expected,
):
    # The classifier labels these as "other" with low confidence.
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert result["status"] == "answered" and expected in result["answer"]
    assert len(result["sources"]) == 1


def test_cheapest_wording_cannot_guess_unknown_products_or_fields(pilot):  # noqa: F811
    for q in (
        "sabse sasta mango cake konsa hai",
        "sabse sasta eggless cake",
        "sabse sasta cake ka weight",
        "sabse kam sugar wala cake",
    ):
        result, _ = pilot.turn(q, "other", confidence=0.2)
        assert result["status"] == "unavailable" and not result["sources"]


def test_cheapest_ties_list_every_minimum(pilot):  # noqa: F811
    pilot.products["d"]["price"] = "45"
    result, _ = pilot.turn("sabse sasta kya hai", "other", confidence=0.2)
    assert {s["slug"] for s in result["sources"]} == {"a", "d"}


def test_verified_wording_is_reused_until_a_fact_changes(pilot):  # noqa: F811
    c = pilot.project.currency
    pilot.products["a"]["price"] = "12.34"
    pilot.provider.phrase.side_effect = lambda facts, lang: (
        f"Choco Slice has a starting price of {facts['starting_price']}."
    )
    for _ in range(3):
        result = ask(pilot.project, "Choco Slice price", "en")
        assert result["reply"] == f"Choco Slice has a starting price of {c}12.34."
    assert pilot.provider.phrase.call_count == 1
    pilot.products["a"]["price"] = "15.00"
    result = ask(pilot.project, "Choco Slice price", "en")
    assert (
        result["reply"].endswith(f"{c}15.00.") and result["wording"] == "model_checked"
    )
    assert pilot.provider.phrase.call_count == 2


def test_rejected_wording_is_remembered_but_outages_are_not(pilot):  # noqa: F811
    pilot.provider.phrase.return_value = "Choco Slice is in stock."
    for _ in range(2):
        assert (
            ask(pilot.project, "Choco Slice price", "en")["wording"] == "catalog_fields"
        )
    assert pilot.provider.phrase.call_count == 1
    pilot.products["a"]["price"] = "16.00"
    pilot.provider.phrase.side_effect = ModelUnavailable()
    for _ in range(2):
        ask(pilot.project, "Choco Slice price", "en")
    assert pilot.provider.phrase.call_count == 3


def test_category_makes_a_product_part_of_its_family(pilot):  # noqa: F811
    from app.knowledge.sections import Section

    pilot.index.sections = lambda: [
        Section(slug="products/a", title="Choco Slice · Category", body="Slice Cakes"),
        # Highlights are marketing text, never a category.
        Section(slug="products/b", title="Choco Roll · Highlights", body="cake lovers"),
        Section(slug="products/gone", title="Missing · Category", body="Cakes"),
    ]
    result, _ = pilot.turn("sabse sasta cake konsa hai", "other", confidence=0.2)
    assert [s["slug"] for s in result["sources"]] == ["a"] and "₹45" in result["answer"]
    result, _ = pilot.turn("cakes under 100", "budget")
    assert [s["slug"] for s in result["sources"]] == ["a"]
    result, _ = pilot.turn("sabse sasta slice cake", "other", confidence=0.2)
    assert [s["slug"] for s in result["sources"]] == ["a"]
    result, _ = pilot.turn("sabse sasta roll konsa hai", "other", confidence=0.2)
    assert [s["slug"] for s in result["sources"]] == ["d"]


def test_without_categories_only_names_define_a_family(pilot):  # noqa: F811
    result, _ = pilot.turn("sabse sasta cake konsa hai", "other", confidence=0.2)
    assert [s["slug"] for s in result["sources"]] == ["e"] and "₹110" in result[
        "answer"
    ]
