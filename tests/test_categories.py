from types import SimpleNamespace

import pytest

from app.knowledge.sections import Section
from app.projects import load_project
from app.rag.categories import category_answer

ROWS = [
    ("a", "Choco Slice", "Slice Cakes"),
    ("b", "Vanilla Slice", "Slice Cakes"),
    ("c", "Berry Roll", "Swiss Rolls"),
]


@pytest.fixture
def world():
    project = load_project()
    sections = [
        Section(slug="products/" + s, title=n + " · Category", body=c)
        for s, n, c in ROWS
    ] + [
        Section(slug="products/gone", title="Gone · Category", body="Ghost Cakes"),
        Section(
            slug="products/a", title="Choco Slice · Highlights", body="Rich and moist"
        ),
    ]
    index = SimpleNamespace(
        scope=project.scope,
        products={s: {"name": n, "slug": s} for s, n, _ in ROWS},
        sections=lambda: sections,
        snapshot={
            "synced_at": __import__("datetime").datetime.now(),
            "snapshot_id": "x",
        },
        snapshot_id="x",
        synced_at="2026-12-22T00:00:00+00:00",
    )
    return project, index


@pytest.mark.parametrize(
    "question,text",
    [
        (
            "how many category in this project",
            "2 product categories: Slice Cakes (2), Swiss Rolls (1)",
        ),
        ("kitni categories hain", "2 product categories hain"),
        (
            "list all categories",
            "Winkies product categories: Slice Cakes (2), Swiss Rolls (1)",
        ),
        ("what types of cakes do you have", "Slice Cakes (2)"),
        ("कितनी कैटेगरी हैं", "2 प्रोडक्ट कैटेगरी"),
    ],
)
def test_categories_are_counted_from_saved_sections_only(world, question, text):
    project, index = world
    result = category_answer(question, index, project, "auto")
    assert result["status"] == "answered" and text in result["answer"]
    assert "Ghost" not in result["answer"] and "Highlights" not in result["answer"]
    assert result["citations"][0]["section_ids"] == [0, 1, 2]


@pytest.mark.parametrize(
    "question",
    [
        "Choco Slice category",
        "Berry Roll price",
        "hello",
        "choco slice pack size category",
    ],
)
def test_product_questions_are_not_taken_over(world, question):
    project, index = world
    assert category_answer(question, index, project, "en") is None


def test_no_category_data_means_no_answer(world):
    project, index = world
    index.sections = lambda: []
    assert category_answer("how many categories", index, project, "en") is None


@pytest.mark.parametrize(
    "typed,real,expected",
    [
        ("cuckes", "cupcake", True),
        ("cupcake", "cupcake", True),
        ("rol", "roll", True),
        ("pan", "pound", False),  # too different to guess
        ("rounds", "pound", False),  # different first letter
        ("swiss", "slice", False),
    ],
)
def test_category_typos_need_a_long_close_match(typed, real, expected):
    from app.rag.categories import close

    assert close(typed, real) is expected


def test_category_with_spare_cake_word_and_about_phrase():
    from app.rag.categories import LISTING

    assert LISTING.sub(" ", "enrobed cake ke bare me batao").split() == [
        "enrobed",
        "cake",
    ]


def test_category_listing_page_slug():
    import re

    for name, slug in (
        ("Swiss Rolls", "swiss-rolls"),
        ("Enrobed", "enrobed"),
        ("Finger Cakes", "finger-cakes"),
    ):
        assert re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") == slug


def test_count_question_patterns():
    from app.rag.categories import COUNT_NOUN, COUNT_Q

    for text in ("kitne products hain", "how many cakes do you have", "total products"):
        assert COUNT_Q.search(text) and COUNT_NOUN.search(text), text
    assert not COUNT_Q.search("price of swiss roll")


def test_link_words_are_dropped_before_a_product_lookup():
    from app.rag.categories import without_link_words

    assert (
        without_link_words("give me link of Choco Swiss Roll")
        == "give me of Choco Swiss Roll"
    )


def _fake_index(products=16):
    from types import SimpleNamespace

    from app.projects import WINKIES

    section = SimpleNamespace(
        slug="home",
        title="Also available on",
        body="Winkies is also available on Blinkit, Zepto, Instamart.",
    )
    return SimpleNamespace(
        scope=WINKIES,
        sections=lambda: [section],
        products={str(n): {} for n in range(products)},
        snapshot={
            "synced_at": __import__("datetime").datetime(2026, 12, 24),
            "snapshot_id": "s",
        },
        snapshot_id="s",
        synced_at="2026-12-24T00:00:00",
    )


def _project():
    return load_project()


def test_where_to_buy_and_website_link_use_the_site_pages():
    from app.rag.categories import website_link, where_to_buy

    index, project = _fake_index(), _project()
    buy = where_to_buy("how can find product in winkies", index, project, "auto")
    assert buy["page"] == "products"
    assert buy["answer"].endswith(
        "Winkies is also available on Blinkit, Zepto, Instamart."
    )
    assert "16" in buy["answer"]
    assert (
        where_to_buy("Choco Swiss Roll price kahan milega", index, project, "auto")
        is None
    )
    site = website_link("winkies website link", index, project, "auto")
    assert site["page"] == "home" and site["sources"][0]["slug"] == "home"
    assert website_link("website privacy policy link", index, project, "auto") is None


def test_product_listing_only_takes_plain_list_requests():
    from app.rag.categories import all_products

    index, project = _fake_index(), _project()
    for question in (
        "show cupcakes",
        "show all cakes under 100",
        "list vanilla cakes",
        "listing price of Novo",
        "vanilla flavour",
    ):
        assert all_products(question, index, project, None, "auto") is None


def test_currency_question_is_answered_from_the_project_currency():
    from app.rag.categories import currency_answer

    index, project = _fake_index(), _project()
    index.products = {"a": {"price": "30.00"}}
    for question in (
        "which currency",
        "give me which currancy use in this winkies",
        "winkies me kaunsi currency hai",
    ):
        out = currency_answer(question, index, project, "auto")
        assert out and "₹" in out["answer"] and out["wording"] == "currency", question
    assert currency_answer("currency of vanilla price", index, project, "auto") is None
    assert currency_answer("cake under 100", index, project, "auto") is None


def test_platform_question_gets_the_shops_the_website_names():
    from app.rag.categories import where_to_buy

    index, project = _fake_index(), _project()
    for question in (
        "In which platform winkies product is listed",
        "which apps sell winkies",
        "winkies kis app par milta hai",
    ):
        out = where_to_buy(question, index, project, "auto")
        assert out and "Blinkit, Zepto, Instamart" in out["answer"], question
    assert (
        where_to_buy("which app is best for vanilla price", index, project, "auto")
        is None
    )


def test_forced_handlers_answer_without_their_trigger_words():
    from app.rag.categories import currency_answer, website_link, where_to_buy

    index, project = _fake_index(), _project()
    index.products = {"a": {"price": "30.00"}}
    # The router decided the kind of question; the handler still reads only saved data.
    assert currency_answer("which money do you accept", index, project, "auto") is None
    assert (
        "₹"
        in currency_answer(
            "which money do you accept", index, project, "auto", force=True
        )["answer"]
    )
    assert website_link("where do I find you online", index, project, "auto") is None
    assert (
        website_link("where do I find you online", index, project, "auto", force=True)[
            "page"
        ]
        == "home"
    )
    assert where_to_buy("is it on instamart", index, project, "auto") is None
    forced = where_to_buy("is it on instamart", index, project, "auto", force=True)
    assert "Blinkit, Zepto, Instamart" in forced["answer"]
    # A question that names a price field is still not a "where to buy" question.
    assert where_to_buy("vanilla price", index, project, "auto", force=True) is None


def _listing_index(count=10):
    from types import SimpleNamespace

    from app.projects import WINKIES

    products = {
        f"p{n:02d}": {
            "slug": f"p{n:02d}",
            "name": f"Cake {n:02d}",
            "price": "50.00",
            "pack": "90GM",
            "description": "",
        }
        for n in range(count)
    }
    return SimpleNamespace(
        scope=WINKIES,
        sections=lambda: [],
        products=products,
        snapshot={
            "synced_at": __import__("datetime").datetime(2026, 12, 24),
            "snapshot_id": "s",
        },
        snapshot_id="s",
        synced_at="2026-12-24T00:00:00",
    )


def test_a_long_listing_offers_the_next_slice_and_the_slice_matches_it():
    from app.rag.categories import all_products, product_range

    index, project = _listing_index(10), _project()
    first = all_products("show all products", index, project, None, "auto")
    assert first["answer"].splitlines()[0] == "Showing 1–4 of 10 Winkies products:"
    assert first["more"] == {
        "label": "Show next 4",
        "question": "show products 5 to 8",
    }
    second = product_range(first["more"]["question"], index, project, None, "auto")
    assert second["answer"].splitlines()[0] == "Showing 5–8 of 10 Winkies products:"
    assert [s["name"] for s in second["sources"]] == [
        f"Cake {n:02d}" for n in range(4, 8)
    ]
    last = product_range(second["more"]["question"], index, project, None, "auto")
    assert [s["name"] for s in last["sources"]] == ["Cake 08", "Cake 09"]
    assert "more" not in last


def test_the_range_request_is_strict_and_speaks_the_visitors_language():
    from app.rag.categories import product_range

    index, project = _listing_index(10), _project()
    for bad in (
        "show products 5 to 20",
        "show products 8 to 5",
        "show products 1 to 9",
        "show products 0 to 3",
        "show products 5 to 8 under 100",
        "products",
        "cake 5 to 8",
    ):
        assert product_range(bad, index, project, None, "auto") is None, bad
    hinglish = product_range("products 5 se 8 dikhao", index, project, None, "auto")
    assert hinglish["answer"].splitlines()[0] == "Winkies ke 10 products me se 5–8:"
    assert hinglish["more"]["label"] == "Agle 2 dikhao"


def _priced_index(count=10):
    index = _listing_index(count)
    for n, row in enumerate(index.products.values()):
        row["price"] = f"{(count - n) * 10}.00"  # Cake 09 is the cheapest
    return index


def test_the_whole_price_list_is_paged_lowest_first_and_pages_do_not_overlap():
    from app.rag.shopping import compare, price_range

    index, project = _priced_index(10), _project()
    first = compare(index, project, None, "en", list(index.products), None)
    lines = first["answer"].splitlines()
    assert lines[0] == "Prices of 10 Winkies products, lowest first. Showing 1–4:"
    assert first["more"] == {"label": "Show next 4", "question": "show prices 5 to 8"}
    second = price_range(first["more"]["question"], index, project, None, "auto")
    third = price_range(second["more"]["question"], index, project, None, "auto")
    names = [s["name"] for page in (first, second, third) for s in page["sources"]]
    assert names == [f"Cake {n:02d}" for n in range(9, -1, -1)]  # each product once
    assert second["answer"].splitlines()[0].endswith("Showing 5–8:")
    assert third["answer"].splitlines()[0].endswith("Showing 9–10:")
    assert "more" not in third


def test_a_price_range_is_strict_and_a_filtered_list_has_no_pager():
    from app.rag.shopping import compare, price_range

    index, project = _priced_index(10), _project()
    for bad in (
        "show prices 5 to 20",
        "show prices 8 to 5",
        "show prices 1 to 9",
        "show prices 0 to 3",
        "prices 5 to 8 under 100",
        "cake prices 5 to 8",
    ):
        assert price_range(bad, index, project, None, "auto") is None, bad
    hinglish = price_range("prices 5 se 8 dikhao", index, project, None, "auto")
    assert "sabse kam pehle. 5–8" in hinglish["answer"]
    assert hinglish["more"]["question"] == "prices 9 se 10 dikhao"
    # Not the whole catalog (a subset, or an upper limit): the old heading, no button.
    some = compare(index, project, None, "en", list(index.products)[:6], None)
    assert "more" not in some and some["answer"].startswith("Prices · 6 products:")


def test_more_continues_the_list_that_was_just_shown():
    from types import SimpleNamespace

    from app.rag.categories import all_products, more_products

    index, project = _priced_index(10), _project()
    first = all_products("show all products", index, project, None, "auto")
    shown = SimpleNamespace(slugs=tuple(s["slug"] for s in first["sources"]))
    nxt = more_products("give me more product", index, project, None, "auto", shown)
    assert nxt["answer"].splitlines()[0] == "Showing 5–8 of 10 Winkies products:"
    assert [s["name"] for s in nxt["sources"]] == [f"Cake {n:02d}" for n in range(4, 8)]
    again = SimpleNamespace(slugs=tuple(s["slug"] for s in nxt["sources"]))
    assert [
        s["name"]
        for s in more_products("more", index, project, None, "auto", again)["sources"]
    ] == ["Cake 08", "Cake 09"]
    end = SimpleNamespace(slugs=("p08", "p09"))
    done = more_products("more", index, project, None, "auto", end)
    assert done["answer"].startswith("That was the last one") and "10" in done["answer"]


def test_more_follows_a_price_list_and_ignores_anything_else():
    from types import SimpleNamespace

    from app.rag.categories import more_products
    from app.rag.shopping import compare

    index, project = _priced_index(10), _project()
    first = compare(index, project, None, "en", list(index.products), None)
    shown = SimpleNamespace(slugs=tuple(s["slug"] for s in first["sources"]))
    nxt = more_products("next", index, project, None, "auto", shown)
    assert nxt["answer"].splitlines()[0].endswith("Showing 5–8:")
    assert [s["name"] for s in nxt["sources"]] == [
        f"Cake {n:02d}" for n in range(5, 1, -1)
    ]
    # No earlier list, a list that is not a slice, or a different request: nothing.
    assert more_products("more", index, project, None, "auto", None) is None
    scattered = SimpleNamespace(slugs=("p00", "p05"))
    assert more_products("more", index, project, None, "auto", scattered) is None
    assert (
        more_products("more cakes under 100", index, project, None, "auto", shown)
        is None
    )
    assert (
        more_products("price of cake 01", index, project, None, "auto", shown) is None
    )


def test_delivery_questions_say_what_is_unknown_and_name_the_shops():
    from app.rag.categories import delivery_answer

    index, project = _listing_index(3), _project()
    shops = SimpleNamespace(
        slug="home",
        title="Also available on",
        body="Winkies is also available on Blinkit.",
    )
    index.sections = lambda: [shops]
    for question in (
        "do you deliver to mumbai",
        "delivery charges kitne hai",
        "cash on delivery available",
        "how long does delivery take",
    ):
        got = delivery_answer(question, index, project, "auto")
        assert got and got["answer"].count("Blinkit") == 1, question
        assert (
            "delivery details" in got["answer"]
            or "delivery ki jaankari" in got["answer"]
        )
    assert delivery_answer("where can I buy", index, project, "auto") is None
    assert delivery_answer("choco delite price", index, project, "auto") is None


def test_complaints_are_heard_without_catching_ordinary_quality_questions():
    from app import dialogue

    project = _project()
    for text in (
        "bekar quality hai",
        "i want to complain about a cake",
        "quality kharab hai",
        "taste kharab hai",
    ):
        assert dialogue.prepare(text, project, "auto")[2] == "complaint", text
    for text in (
        "what is the quality of english tea cake",
        "is the quality good",
        "how do i contact for a quality complaint",
    ):
        assert dialogue.prepare(text, project, "auto")[2] != "complaint", text


def _claim(question, index=None):
    from app.rag.categories import claim_check

    return claim_check(question, index or _priced_index(10), _project(), "auto")


def test_a_stated_price_is_never_called_true_or_false_because_shop_prices_differ():
    for question in (
        "Cake 03 ki price 70 rupay hai na",
        "is Cake 03 price 500 rupees, right?",
    ):
        got = _claim(question)
        assert got["wording"] == "claim_check"
        assert got["sources"] == [{"name": "Cake 03", "slug": "p03"}]
        assert got["citations"][0]["fields"] == ["name", "price"]
        text = got["answer"]
        assert text.startswith(("Cake 03 is ₹70.", "Cake 03 ka price ₹70 hai."))
        # Nothing about the shop apps: the card's links show their own price.
        assert "Blinkit" not in text and "differ" not in text and "alag" not in text
        # Nothing about the number the visitor stated, and no yes or no.
        assert "500" not in text and "Yes" not in text and "No." not in text
        assert "Haan" not in text and "Nahi" not in text


def test_a_stated_pack_size_is_confirmed_or_corrected():
    assert _claim("cake 03 90gm ka hai right")["answer"].startswith("Haan")
    wrong = _claim("cake 03 is 200 g, correct?")["answer"]
    assert wrong == "No. Cake 03 comes in 90GM, not 200g."


def test_cheapest_and_priciest_claims_state_the_website_prices_without_yes_or_no():
    mine = _claim("cake 09 sabse sasta hai na")["answer"]
    assert "sabse kam hai, ₹10." in mine and "Nahi" not in mine and "Haan" not in mine
    other = _claim("cake 03 is the cheapest, right?")["answer"]
    assert "The lowest is Cake 09, at ₹10." in other
    assert "Blinkit" not in other and "No." not in other and "Yes" not in other
    top = _claim("cake 00 is the most expensive, isn't it")["answer"]
    assert top.startswith("Cake 00 has the highest price, ₹100.")


def test_a_claim_is_only_checked_when_it_is_one_clear_claim_about_one_product():
    assert _claim("cake 03 price 70") is None  # a plain question, no claim cue
    assert _claim("is it 70 rupees, right?") is None  # no product named
    assert _claim("cake 03 is 70 rupees and 90 g, right?") is None  # two claims
    assert _claim("cake 03 is 70 or 80 rupees, right?") is None  # two numbers
    assert _claim("cake 03 is vegan, right?") is None  # nothing to check against


def test_a_bare_number_next_to_the_word_price_is_a_price_claim():
    for question in (
        "cake 03 price is 70, right?",
        "cake 03 ka price 500 hai na",
    ):
        got = _claim(question)
        assert got and got["wording"] == "claim_check", question
        assert "₹70" in got["answer"] and "500" not in got["answer"]


def test_under_and_above_on_one_amount_asks_which_way():
    from app.rag.shopping import BOTH_WAYS

    assert all("{limit}" in text for text in BOTH_WAYS.values())
