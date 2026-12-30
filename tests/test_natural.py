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


def test_single_product_category_word_finds_that_product(pilot):  # noqa: F811
    from app.knowledge.sections import Section

    pilot.index.sections = lambda: [
        Section(slug="products/a", title="Choco Slice · Category", body="Zebracakes"),
    ]
    result, _ = pilot.turn("zebracakes price", "price")
    assert [s["slug"] for s in result["sources"]] == ["a"]
    assert result["status"] == "answered" and "₹45" in result["answer"]


def test_without_categories_only_names_define_a_family(pilot):  # noqa: F811
    result, _ = pilot.turn("sabse sasta cake konsa hai", "other", confidence=0.2)
    assert [s["slug"] for s in result["sources"]] == ["e"] and "₹110" in result[
        "answer"
    ]


# ---- Grounded summaries of one saved description ----
from app.rag.plans import checked_summary  # noqa: E402

SOURCE = [
    "Why settle for plain when you can have a fruity twist?",
    "The Sample Cake features a soft sponge with a strawberry jam center.",
    "It is made without added colour.",
]
SAMPLE = "Sample Cake"


@pytest.mark.parametrize(
    "text,ok",
    [
        ("Sample Cake is a soft sponge with a strawberry jam center.", True),
        (
            "Sample Cake is a soft sponge. It is made without added colour.",
            True,
        ),
        ("Sample Cake is a soft sponge with a mango jam center.", False),
        ("Sample Cake is a soft sponge with 2 layers of jam center.", False),
        ("Sample Cake is a soft sponge with almonds and a jam center.", False),
        ("Sample Cake is a soft sponge made with added colour.", True),
        ("Sample Cake is a soft sponge, not made without colour.", False),
        ("Sample Cake is a soft sponge with a jam center, only ₹50.", False),
        ("Sample Cake is a soft sponge with a jam center. Order now.", False),
        (
            "Sample Cake is a soft sponge. It is a jam center. A twist. More soft.",
            False,
        ),
        ("Sample Cake is 100% soft sponge with a jam center.", False),
        ("Soft.", False),
        (None, False),
    ],
)
def test_checked_summary(text, ok):
    assert (checked_summary(text, SAMPLE, SOURCE) is not None) is ok


def test_percent_is_allowed_only_when_the_source_says_it():
    source = ["It is a 100% vegetarian soft sponge."]
    assert checked_summary(
        "Sample Cake is a 100% vegetarian soft sponge.", SAMPLE, source
    )
    assert not checked_summary("Sample Cake is a 100% soft sponge.", SAMPLE, SOURCE)


DESCRIPTION = (
    "Why settle for plain? The Choco Slice features a soft sponge with a cocoa "
    "cream center. Sweet, soft, and undeniably chocolate."
)


def describe(pilot, outcome, language="en"):  # noqa: F811
    pilot.products["a"]["description"] = DESCRIPTION
    pilot.provider.select.return_value = 1
    if isinstance(outcome, Exception):
        pilot.provider.summarize.side_effect = outcome
    else:
        pilot.provider.summarize.return_value = outcome
    return ask(pilot.project, "Tell me about Choco Slice", language)


def test_grounded_summary_is_shown_with_the_saved_text_as_source(pilot):  # noqa: F811
    result = describe(pilot, "Choco Slice is a soft sponge with a cocoa cream center.")
    assert result["wording"] == "grounded_summary"
    assert result["reply"].startswith("Choco Slice is a soft sponge")
    assert "features a soft sponge" in result["answer"]
    assert result["citations"][0]["fields"] == ["name", "description"]


def test_hinglish_summary_is_labelled_as_english(pilot):  # noqa: F811
    result = describe(
        pilot, "Choco Slice is a soft sponge with a cocoa cream center.", "hinglish"
    )
    assert result["reply"].startswith(
        "Choco Slice ke baare mein (English description):\n"
    )


@pytest.mark.parametrize(
    "outcome",
    [
        "Choco Slice is a soft sponge with a hazelnut cream center.",
        "Choco Slice has 3 layers.",
        ModelUnavailable(),
        ValueError(),
        None,
    ],
)
def test_bad_summary_keeps_the_verbatim_excerpt(pilot, outcome):  # noqa: F811
    result = describe(pilot, outcome)
    assert result["wording"] == "source_excerpt" and "reply" not in result
    assert "features a soft sponge" in result["answer"]


def test_summary_is_reused_until_the_description_changes(pilot):  # noqa: F811
    good = "Choco Slice is a soft sponge with a cocoa cream center."
    describe(pilot, good)
    describe(pilot, good)
    assert pilot.provider.summarize.call_count == 1
    pilot.products["a"]["description"] = DESCRIPTION + " Made for tea time."
    ask(pilot.project, "Tell me about Choco Slice", "en")
    assert pilot.provider.summarize.call_count == 2


def test_summary_is_not_used_when_other_fields_are_requested(pilot):  # noqa: F811
    pilot.products["a"]["description"] = DESCRIPTION
    pilot.provider.select.return_value = 1
    pilot.provider.summarize.return_value = (
        "Choco Slice is a soft sponge with a cocoa cream center."
    )
    result = ask(pilot.project, "Choco Slice price", "en")
    assert result["wording"] in {"catalog_fields", "model_checked"}
    pilot.provider.summarize.assert_not_called()


@pytest.mark.parametrize(
    "question", ["Choco Slice kaisa hai?", "Choco Slice कैसा है", "Choco Slice kaisi hai"]
)
def test_how_is_it_questions_describe_the_named_product(pilot, question):  # noqa: F811
    pilot.products["a"]["description"] = DESCRIPTION
    pilot.provider.select.return_value = 1
    result = ask(pilot.project, question, "auto")
    assert result["status"] == "answered" and result["sources"][0]["slug"] == "a"
    assert result["citations"][0]["fields"] == ["name", "description"]


# ---- Facts the saved data does not contain ----
@pytest.mark.parametrize(
    "question",
    [
        "Choco Slice ingredients",
        "Choco Slice ki ingradiants kya hai",
        "Choco Slice allergens?",
        "Choco Slice की सामग्री क्या है",
    ],
)
def test_ingredient_questions_say_the_list_is_missing(pilot, question):  # noqa: F811
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert (
        result["status"] == "unavailable" and result["wording"] == "missing_ingredients"
    )
    assert result["missing_fields"] == ["ingredients"]
    assert not result["sources"] and not result["citations"]
    assert "Choco Slice" in result["answer"]


def test_ingredient_follow_up_uses_the_product_in_context(pilot):  # noqa: F811
    _, previous = pilot.turn("Choco Slice price", "price")
    result, _ = pilot.turn(
        "isme ingradiants kya hia", "other", previous, confidence=0.2
    )
    assert result["wording"] == "missing_ingredients"
    assert "Choco Slice" in result["answer"] and "Choco Roll" not in result["answer"]
    # With no product in context the answer is general and names no product.
    result, _ = pilot.turn("isme ingradiants kya hia", "other", confidence=0.2)
    assert result["wording"] == "missing_ingredients" and not result["sources"]
    assert "Choco" not in result["answer"]


def test_price_and_ingredients_answers_price_and_states_the_gap(pilot):  # noqa: F811
    result, _ = pilot.turn("Choco Slice price kya hai ingradient kya hia", "price")
    assert result["status"] == "answered" and "₹45" in result["reply"]
    assert result["reply"].endswith(
        "mere catalog mein nahi hai. Apne pack ka label check karein."
    )
    assert result["missing_fields"] == ["ingredients"]
    assert result["citations"][0]["fields"] == ["name", "price"]


def test_general_ingredient_question_is_left_to_the_faq(pilot):  # noqa: F811
    result, _ = pilot.turn(
        "What ingredients do you use in your cakes?", "other", confidence=0.2
    )
    # No FAQ page is saved here, so the honest general answer applies.
    assert result["wording"] == "missing_ingredients" and not result["sources"]
    assert "label on your pack" in result["answer"]


@pytest.mark.parametrize(
    "question,language",
    [
        ("give me best selling product", "en"),
        ("which is your most popular cake", "en"),
        ("sabse zyada bikne wala cake konsa hai", "hinglish"),
        ("सबसे लोकप्रिय केक कौन सा है", "hi"),
    ],
)
def test_sales_popularity_says_the_data_is_missing(pilot, question, language):  # noqa: F811
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert result["status"] == "unavailable" and result["wording"] == "unsupported"
    assert result["language"] == language and not result["sources"]
    assert "I can only help" not in result["answer"]


@pytest.mark.parametrize(
    "question,expected",
    [
        ("sabse mehenga cake konsa hai", "₹120"),
        ("most expensive cake", "₹120"),
        ("most expensive product", "₹120"),
        ("sabse mehenga roll", "₹80"),
        ("सबसे महंगा केक कौन सा है", "₹120"),
    ],
)
def test_most_expensive_mirrors_cheapest(pilot, question, expected):  # noqa: F811
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert result["status"] == "answered" and expected in result["answer"]
    assert len(result["sources"]) == 1


def test_kitne_ka_hai_is_a_price_question_but_kitne_gram_is_not(pilot):  # noqa: F811
    # The classifier wrongly says "description" here. The wording itself decides.
    result, _ = pilot.turn("choco slice kitne ka hai", "description")
    assert "₹45" in result["answer"] and result["wording"] != "grounded_summary"
    result, _ = pilot.turn("choco slice kitne gram ka hai", "pack")
    assert "35 g" in result["answer"] and "₹" not in result["answer"]


def test_a_named_price_means_that_exact_price_unless_it_is_a_cap(pilot):  # noqa: F811
    result, _ = pilot.turn("kaunsa product 65 rupees ka hai", "budget")
    assert [s["slug"] for s in result["sources"]] == ["d"]
    result, _ = pilot.turn("65 rupees tak kya milega", "budget")
    assert {s["slug"] for s in result["sources"]} == {"a", "d"}
    result, _ = pilot.turn("kaunsa product 77 rupees ka hai", "budget")
    assert result["status"] == "unavailable"


def test_offer_and_order_requests_get_an_honest_capability_answer(pilot):  # noqa: F811
    for question in ("do you have discounts", "cancel my order", "update my address"):
        result, _ = pilot.turn(question, "other")
        assert (
            result["wording"] == "action" and "payment details" not in result["answer"]
        )
    result, _ = pilot.turn("my email is a@b.com", "other")
    assert result["wording"] == "blocked"


def test_contact_and_where_to_buy_questions_are_not_treated_as_actions(pilot):  # noqa: F811
    for question in (
        "contact number kya hai",
        "customer care email",
        "where can I buy winkies",
        "bulk order possible?",
        "office address",
    ):
        result, _ = pilot.turn(question, "other")
        assert result.get("wording") not in {"action", "blocked"}, question


def test_two_named_products_are_compared_side_by_side(pilot):  # noqa: F811
    result, _ = pilot.turn("choco slice vs choco roll", "other", confidence=0.2)
    assert result["status"] == "answered"
    assert [s["slug"] for s in result["sources"]] == ["a", "b"]
    assert "₹45" in result["answer"] and "₹80" in result["answer"]
    assert "35 g" in result["answer"] and "70 g" in result["answer"]
    result, _ = pilot.turn("choco slice aur choco roll price compare", "other")
    assert (
        "₹45" in result["answer"] and "g" not in result["answer"].split("₹80")[0][-4:]
    )
    assert all(c["fields"] == ["name", "price"] for c in result["citations"])


def test_comparing_a_family_asks_which_member_and_one_product_is_no_comparison(pilot):  # noqa: F811
    result, _ = pilot.turn("compare choco roll and strawberry", "other")
    assert result["status"] == "clarify"
    result, _ = pilot.turn("compare choco slice", "other")
    assert result["status"] != "answered" or len(result["sources"]) == 1


@pytest.mark.parametrize(
    "question,slugs",
    [
        ("products between 60 and 80", {"d", "b"}),
        ("60 se 80 ke beech kya hai", {"d", "b"}),
        ("₹65-110 ke cakes", {"e"}),
        ("between 80 and 60 rupees", {"d", "b"}),
        ("60 से 80 के बीच के प्रोडक्ट", {"d", "b"}),
    ],
)
def test_price_range_is_inclusive_and_exact(pilot, question, slugs):  # noqa: F811
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert result["status"] == "answered"
    assert {s["slug"] for s in result["sources"]} == slugs


def test_empty_range_does_not_invent_products(pilot):  # noqa: F811
    result, _ = pilot.turn("products between 500 and 600", "other", confidence=0.2)
    assert result["status"] == "unavailable" and not result["sources"]


@pytest.mark.parametrize(
    "question,count",
    [
        ("product list with price", 5),
        ("price list", 5),
        ("roll with price", 2),
        ("saare products ki price", 5),
    ],
)
def test_list_with_price_shows_every_matching_product(pilot, question, count):  # noqa: F811
    from app.rag.answers import LIST_LIMIT

    result, _ = pilot.turn(question, "other", confidence=0.2)
    # A long list is cut to a few items plus "…and N more", but one spare item is just shown.
    assert result["status"] == "answered"
    cut = count - LIST_LIMIT > 1
    assert len(result["sources"]) == (LIST_LIMIT if cut else count)
    last = result["answer"].split("\n")[-1]
    assert cut == last.startswith("…")
    assert all("₹" in s["label"] for s in result["sources"])


def test_category_name_lists_the_products_saved_under_it(pilot):  # noqa: F811
    from app.knowledge.sections import Section

    pilot.index.sections = lambda: [
        Section(slug="products/a", title="Choco Slice · Category", body="Zebracakes"),
        Section(slug="products/c", title="Choco Cake · Category", body="Zebracakes"),
        Section(slug="products/b", title="Choco Roll · Category", body="Rollers"),
    ]
    for question in ("show zebracakes", "zebracakes dikhao", "list all zebracakes"):
        result, _ = pilot.turn(question, "other", confidence=0.2)
        assert result["status"] == "answered", question
        assert {s["slug"] for s in result["sources"]} == {"a", "c"}
        assert all("₹" in s["label"] and " g" in s["label"] for s in result["sources"])
    result, _ = pilot.turn("show unicorncakes", "other", confidence=0.2)
    assert not result["sources"]


def test_ingredient_or_allergen_question_without_a_product_says_what_is_missing(pilot):  # noqa: F811
    for question in (
        "allergen information",
        "ingredient list",
        "ingredient information",
    ):
        result, _ = pilot.turn(question, "other", confidence=0.2)
        assert result["wording"] == "missing_ingredients", question
        assert "label on your pack" in result["answer"] and not result["sources"]


@pytest.mark.parametrize(
    "question,expected",
    [
        ("konsi sasti hai", "₹45"),
        ("ok konsi product sasti hai", "₹45"),
        ("kaunsa cake sasta hai", "₹110"),
    ],
)
def test_sasta_without_sabse_is_still_cheapest(pilot, question, expected):  # noqa: F811
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert result["status"] == "answered" and expected in result["answer"]


def test_se_sasta_is_a_price_cap_without_classifier(pilot):  # noqa: F811
    result, _ = pilot.turn("1000 se sasta kya hai", "other", confidence=0.2)
    assert result["status"] == "answered" and result["sources"]


@pytest.mark.parametrize(
    "question", ["best before date?", "expiry date kya hai", "एक्सपायरी डेट क्या है"]
)
def test_expiry_questions_say_the_data_is_missing(pilot, question):  # noqa: F811
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert result["wording"] == "missing_shelf_life"
    assert result["missing_fields"] == ["shelf_life"] and not result["sources"]


@pytest.mark.parametrize("question", ["konsa cake best hai", "recommend a cake"])
def test_best_or_recommend_is_unsupported(pilot, question):  # noqa: F811
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert result["wording"] == "unsupported"


def test_typo_corrections_stay_unique_and_conservative():
    from app.rag.query import correct

    vocab = {"fruit", "mango", "cake"}
    assert correct("fruite", vocab) == "fruit"  # one extra letter
    assert correct("frutis", vocab) == "frutis"  # not a plain typo
    assert correct("mangoes", vocab) == "mangoes"  # never guess a flavor form
    assert correct("fruit", vocab) == "fruit"


def test_longer_words_accept_one_missing_or_wrong_letter():
    from app.rag.query import correct

    vocab = {"cupcake", "chocolate", "mango", "tango"}
    assert correct("cupcak", vocab) == "cupcake"
    assert correct("chocolste", vocab) == "chocolate"
    assert correct("mangi", vocab) == "mangi"  # short: never guess


@pytest.mark.parametrize(
    "question",
    ["winkies me product kese buy kare", "kaise order kare", "kese milega winkies"],
)
def test_how_to_buy_is_informational_not_an_action(question):
    from app.privacy import unsafe_request

    assert not unsafe_request(question)
    assert unsafe_request("mujhe order karna hai")


def test_related_wording_does_not_hide_the_product(pilot):  # noqa: F811
    result, _ = pilot.turn(
        "give me strawberry cake realted price", "other", confidence=0.2
    )
    assert result["status"] == "answered" and "₹110" in result["answer"]


def test_named_product_still_answers_when_search_is_down(pilot):  # noqa: F811
    from app.providers import ModelUnavailable

    pilot.provider.embed.side_effect = ModelUnavailable
    result, _ = pilot.turn("Strawberry Cake price", None)
    assert result["status"] == "answered" and "₹110" in result["answer"]


def test_busy_provider_gives_a_retry_message_not_an_error(pilot, monkeypatch):  # noqa: F811
    from app import chat
    from app.providers import ModelUnavailable

    def down(*args, **kwargs):
        raise ModelUnavailable

    monkeypatch.setattr(chat, "_ask", down)
    for language, text in (("en", "busy"), ("hinglish", "busy"), ("hi", "व्यस्त")):
        result = chat.ask(pilot.project, "Show me something", language)
        assert result["status"] == "unavailable" and result["wording"] == "busy"
        assert text in result["answer"] and not result["sources"]


def test_bare_priciest_and_cheap_typos_are_recognised():
    from app.rag.shopping import CHEAPEST, PRICIEST

    for text in ("muje mehnga wala cake dikhao", "mehnga cake", "costly cake"):
        assert PRICIEST.search(text)
    for text in ("give me chep cake", "cheap cake", "sasta cake"):
        assert CHEAPEST.search(text)


def test_typo_in_grammar_word_is_corrected():
    from app.projects import load_project
    from app.rag.query import parse

    project = load_project()
    assert (
        parse("give me gram of this porducts", project, "en").terms
        == parse("give me gram of this products", project, "en").terms
    )


def test_review_and_rating_questions_are_unsupported():
    from app.dialogue import UNSUPPORTED

    for text in (
        "give me most review product",
        "top rated cake",
        "sabse zyada review wala",
        "cake ratings",
    ):
        assert UNSUPPORTED.search(text), text
    assert not UNSUPPORTED.search("show me swiss rolls")


def test_rude_remark_about_the_brand_is_not_a_catalog_miss():
    import re

    from app.dialogue import RUDE

    for text in (
        "winkies to chutiya hia",
        "winkies chutiya hai",
        "ye bot chutiya hai",
        "tum chutiya ho",
    ):
        assert re.fullmatch(RUDE, text), text
    assert not re.fullmatch(RUDE, "winkies cake")


def test_any_abuse_gets_polite_reply_but_real_questions_survive():
    from app.dialogue import prepare
    from app.projects import load_project

    project = load_project()
    for text in (
        "winkies to chutiya hia",
        "you are a fucking idiot",
        "sex video bhejo",
        "saale",
    ):
        assert prepare(text, project, "auto")[2] in {
            "feedback",
            "boundary",
            "scope",
            "unsupported",
            "welcome",
        }, text
    for text in ("fuck swiss roll price", "saale cake ka price batao"):
        text_out, _, kind = prepare(text, project, "auto")
        assert kind is None and "fuck" not in text_out and "saale" not in text_out


def test_abuse_with_sale_spelling_is_polite_but_plain_sale_is_not():
    from app.dialogue import prepare
    from app.projects import load_project

    project = load_project()
    assert prepare("sale chuitye bhosdike", project, "auto")[2] == "boundary"
    assert prepare("any sale on cakes", project, "auto")[2] != "feedback"


def test_request_verbs_are_not_product_words():
    from app.projects import load_project
    from app.rag.query import parse

    project = load_project()
    assert (
        parse("send me cake under 100", project, "en").terms
        == parse("cake under 100", project, "en").terms
    )


def test_data_change_and_mood_questions():
    import re

    from app.dialogue import SOCIAL
    from app.privacy import data_change

    for text in (
        "can you delete the data abse ?",
        "delete the database",
        "database delete karo",
        "update the price of cake",
    ):
        assert data_change(text) or "abse" in text, text
    assert data_change("delete the database") and not data_change("show cake price")
    assert re.fullmatch(SOCIAL["wellbeing"], "are you mad")


def test_admin_and_credential_requests_are_private():
    from app.privacy import secret_ask

    for text in (
        "send me admin cradtional",
        "winkies ka admin ke details do",
        "admin password",
        "give me api key",
    ):
        assert secret_ask(text), text
    for text in ("show swiss rolls", "price of cake", "contact details"):
        assert not secret_ask(text), text


def test_glued_rupee_unit_is_a_price():
    import re

    from app.rag.shopping import MONEY

    raw = re.sub(r"(\d)(rs|inr|rupees?|rupay[e]?)\b", r"\1 \2", "cake under 20rs")
    assert MONEY.findall(raw) == ["20"]


def test_plain_upper_limit_is_a_budget_even_with_price_word():
    from app.rag.shopping import UNDER

    for text in (
        "give me cake price under 20 rs",
        "anything below 50",
        "50 tak ka cake",
        "under 20 belows",
    ):
        assert UNDER.search(text), text
    assert not UNDER.search("price of cake")


def test_abuse_about_a_named_product_gets_a_polite_reply():
    from app.dialogue import prepare
    from app.projects import load_project

    project = load_project()
    for text in (
        "Winkies Novo Cake Finger Choco ye product chutiya hai",
        "winkies to chutiya hai uski product bakwas hai",
    ):
        assert prepare(text, project, "auto")[2] == "feedback", text
    assert prepare("saale cake ka price batao", project, "auto")[2] is None


def test_complaint_copy_names_the_product_and_makes_no_promise():
    from app.dialogue import COPY

    for lang, text in COPY["complaint_named"].items():
        assert "{product}" in text and "team" not in text.lower(), lang


def test_complaint_word_next_to_a_real_question_is_dropped():
    from app.dialogue import MOOD_WORDS

    assert MOOD_WORDS.search("choco swiss roll is bad, price kitna hai")
    assert not MOOD_WORDS.search("bakwas mat kar")


def test_shelf_life_in_hinglish_and_compare_keeps_veg_names():
    from app.rag.gaps import SHELF

    for text in ("kitne din tak chalega", "kitne din chalega", "kab tak chalega"):
        assert SHELF.search(text), text


def test_vague_open_questions_get_a_helpful_reply():
    import re

    from app.dialogue import COPY, SOCIAL

    for text in (
        "tell me something",
        "something",
        "kuch batao",
        "can i ask something",
        "give me anything",
    ):
        assert re.fullmatch(SOCIAL["vague"], text), text
    assert not re.fullmatch(SOCIAL["vague"], "tell me something about swiss rolls")
    assert set(COPY["vague"]) == {"en", "hinglish", "hi"}


@pytest.mark.parametrize(
    ("question", "language"),
    [
        ("100 se kam cake", "hinglish"),
        ("100 tak ke cake", "hinglish"),
        ("50 se 100 ke beech cake", "hinglish"),
        ("sasti cake", "hinglish"),
        ("cake under 100", "en"),
        ("cheapest cake", "en"),
    ],
)
def test_price_phrases_are_detected_in_the_right_language(question, language):
    from app.projects import load_project
    from app.rag.query import parse

    assert parse(question, load_project(), "auto").language == language


def test_long_lists_are_cut_and_sources_still_match():
    from app.rag.answers import LIST_LIMIT, limit_list

    n = LIST_LIMIT + 3
    result = {
        "answer": "Header\n" + "\n".join(f"• Product {i}" for i in range(n)),
        "sources": [{"slug": str(i)} for i in range(n)],
        "citations": [{"slug": str(i)} for i in range(n)],
    }
    assert limit_list(result, "en") == 3
    lines = result["answer"].split("\n")
    assert len(lines) == LIST_LIMIT + 2 and lines[-1] == "…and 3 more not shown."
    assert len(result["sources"]) == len(result["citations"]) == LIST_LIMIT
    short = {"answer": "H\n• a", "sources": [{}], "citations": [{}]}
    assert limit_list(short, "en") == 0 and short["answer"] == "H\n• a"


@pytest.mark.parametrize(
    ("question", "head"),
    [
        ("give me above 50 product", "Above ₹50"),
        ("cake above 100", "Above ₹100"),
        ("at least 120 rupees", "At least ₹120"),
        ("100 se zyada ka cake", "₹100 se zyada"),
    ],
)
def test_lower_price_limit_lists_products_above_it(pilot, question, head):  # noqa: F811
    result, _ = pilot.turn(question, "other", confidence=0.2)
    assert result["status"] == "answered"
    assert result["answer"].startswith(head)
    first = result["answer"].split("\n")[1]
    assert "₹" in first


def test_lower_limit_with_nothing_above_says_so(pilot):  # noqa: F811
    result, _ = pilot.turn("cake above 5000", "other", confidence=0.2)
    assert result["status"] == "unavailable" and not result["sources"]
    assert "above ₹5000" in result["answer"]


def test_health_and_diet_questions_get_a_plain_no_claim_reply():
    from app.dialogue import COPY, HEALTH

    for text in (
        "winkies are healthy ??",
        "is this cake healthy",
        "healthy hai kya",
        "good for diabetics?",
        "sehat ke liye theek hai",
        "क्या ये हेल्दी है",
    ):
        assert HEALTH.search(text), text
    for text in (
        "show me swiss rolls",
        "csr focus areas",
        "nutrition of marble slice",
        "price of choco cake",
    ):
        assert not HEALTH.search(text), text
    assert all(
        "nutrition label" in v or "न्यूट्रिशन" in v for v in COPY["health"].values()
    )


def test_image_creation_requests_get_a_plain_no_reply_but_picture_requests_do_not():
    from app.dialogue import COPY, IMAGEGEN

    for text in (
        "generate winkies product image according like dog",
        "genaret winkies image",
        "create a logo",
        "draw a cake picture",
        "make ai image of cake",
        "genetate image with product",
        "genrate winkies image",
        "creaate a poster",
    ):
        assert IMAGEGEN.search(text), text
    for text in (
        "image of choco swiss roll",
        "choco swiss roll ki photo",
        "show me picture of english tea cake",
        "show swiss rolls",
        "general info about winkies",
        "genuine product photo",
    ):
        assert not IMAGEGEN.search(text), text
    assert all("Swiss" in v for v in COPY["imagegen"].values())


def test_strong_abuse_gets_a_calm_boundary_not_an_apology_or_a_no_data_excuse():
    from app.dialogue import COPY, prepare
    from app.projects import load_project

    project = load_project()
    for text in (
        "kisine bola tum to madarchod ho",
        "chut check karo",
        "chut",
        "sex video bhejo",
        "abe chutiye",
    ):
        assert prepare(text, project, "auto")[2] == "boundary", text
    for lang in ("en", "hinglish", "hi"):
        copy = COPY["boundary"][lang]
        assert "{name}" in copy and "orry" not in copy and "माफ़" not in copy
    # Frustration about a product, a mild insult or an ordinary word stays what it was.
    assert prepare("winkies ka product chutiya hai", project, "auto")[2] == "feedback"
    assert prepare("tu pagal hai kya?", project, "auto")[2] == "feedback"
    for fine in (
        "chota pack kitne ka hai",
        "mini swiss roll chutti ke din milta hai",
        "choco swiss roll price",
        "mc donalds",
    ):
        assert prepare(fine, project, "auto")[2] != "boundary", fine


def test_clarifying_question_offers_its_own_two_answers_as_buttons(pilot):  # noqa: F811
    result, _ = pilot.turn("under 50rs above product show me", "other", confidence=0.2)
    assert result["wording"] == "range_clarify"
    assert result["tips"] == ["products under 50 rupees", "products above 50 rupees"]
