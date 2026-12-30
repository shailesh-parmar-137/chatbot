"""Product cards: picture and platform links are checked on the way in and on the way out."""

from datetime import datetime
from types import SimpleNamespace

import pytest

from app import media
from app.projects import load_project


@pytest.mark.parametrize(
    "platform,url",
    [
        ("blinkit", "https://blinkit.com/prn/winkies-cake/prid/679805"),
        ("zepto", "https://www.zepto.com/pn/winkies-cake/pvid/abc"),
        ("instamart", "https://www.swiggy.com/instamart/item/E6WSK7ZN70"),
    ],
)
def test_real_shop_links_are_kept(platform, url):
    assert media.clean_link(platform, url) == url


@pytest.mark.parametrize(
    "platform,url",
    [
        ("blinkit", "http://blinkit.com/prn/x/prid/1"),
        ("blinkit", "https://blinkit.com.evil.example/prn/x"),
        ("blinkit", "https://evil.example/blinkit.com/prn/x"),
        ("blinkit", "https://user:pw@blinkit.com/prn/x"),
        ("blinkit", "https://blinkit.com:8443/prn/x"),
        ("blinkit", "https://blinkit.com/other/x"),
        ("zepto", "https://www.zepto.com/pn/x y"),
        ("zepto", "javascript:alert(1)"),
        ("instamart", "https://www.swiggy.com/food/x"),
        ("amazon", "https://amazon.in/x"),
        ("blinkit", ""),
        ("blinkit", None),
    ],
)
def test_unsafe_or_foreign_links_are_dropped(platform, url):
    assert media.clean_link(platform, url) is None


def test_picture_must_be_https_on_the_storage_host():
    ok = "http://api.winkies.synnnc.com/storage/019e/conversions/FOP-(1)-thumbnail.jpg"
    assert media.clean_image([{"thumbnail": ok}]).startswith("https://api.winkies")
    assert (
        media.clean_image([{"thumbnail": "https://evil.example/storage/a.jpg"}]) == ""
    )
    assert (
        media.clean_image([{"thumbnail": "https://api.winkies.synnnc.com/x.jpg"}]) == ""
    )
    assert (
        media.clean_image(
            [{"thumbnail": "https://api.winkies.synnnc.com/storage/a.jpg?x=1"}]
        )
        == ""
    )
    # The full picture is used only when there is no usable thumbnail.
    both = [
        {
            "thumbnail": "https://evil.example/a.jpg",
            "url": "https://api.winkies.synnnc.com/storage/a.png",
        }
    ]
    assert media.clean_image(both).endswith("/storage/a.png")
    assert media.clean_image(None) == ""


def test_links_come_from_the_product_metadata_only():
    details = {
        "description": '<!--QC:{"blinkit":"https://blinkit.com/prn/hidden/prid/9"}-->',
        "images": [],
        "model_meta": [
            {"meta_key": "weight_pack", "meta_value": "90GM"},
            {"meta_key": "My name", "meta_value": "Winkies"},
            {"meta_key": "qc_Zepto", "meta_value": "https://www.zepto.com/pn/a/pvid/1"},
            {
                "meta_key": "qc_Blinkit",
                "meta_value": "https://blinkit.com/prn/a/prid/2",
            },
            {
                "meta_key": "qc_Blinkit",
                "meta_value": "https://blinkit.com/prn/b/prid/3",
            },
            {
                "meta_key": "qc_Swiggy Instamart",
                "meta_value": "http://swiggy.com/instamart/x",
            },
        ],
    }
    found = media.from_details(details)
    assert [link["platform"] for link in found["links"]] == ["blinkit", "zepto"]
    assert found["links"][0]["url"].endswith("/prid/2"), "the first valid link wins"
    assert media.from_details({}) == {"image": "", "links": []}


class Conn:
    """Answers the media query, or fails like a database without the table."""

    def __init__(self, rows=(), broken=False):
        self.rows, self.broken = rows, broken

    def transaction(self):
        from contextlib import nullcontext

        return nullcontext()

    def execute(self, *_):
        if self.broken:
            raise RuntimeError("relation does not exist")
        return SimpleNamespace(fetchall=lambda: list(self.rows))


def world(prices=True):
    project = load_project()
    if not prices:
        project = project.model_copy(update={"allowed_fields": ["name", "pack"]})
    products = (
        {
            s: {"name": n, "slug": s, "price": p, "pack": "90GM", "description": ""}
            for s, n, p in [
                ("a", "Choco Slice", "30.00"),
                ("b", "Berry Roll", "120.00"),
            ]
            | {f"x{i}": (f"Extra {i}", "10.00") for i in range(6)}.items()
        }
        if False
        else {
            "a": {
                "name": "Choco Slice",
                "slug": "a",
                "price": "30.00",
                "pack": "90GM",
                "description": "",
            },
            "b": {
                "name": "Berry Roll",
                "slug": "b",
                "price": "120.00",
                "pack": "",
                "description": "",
            },
            **{
                f"x{i}": {
                    "name": f"Extra {i}",
                    "slug": f"x{i}",
                    "price": "10.00",
                    "pack": "1GM",
                    "description": "",
                }
                for i in range(6)
            },
        }
    )
    index = SimpleNamespace(scope=project.scope, products=products)
    return project, index


def answer(slugs, **extra):
    return {
        "status": "answered",
        "wording": "category_listing",
        "sources": [{"name": s, "slug": s} for s in slugs],
        **extra,
    }


def rows():
    return [
        {
            "slug": "a",
            "image": "https://api.winkies.synnnc.com/storage/a/a.jpg",
            "links": [
                {"platform": "blinkit", "url": "https://blinkit.com/prn/a/prid/1"},
                {"platform": "blinkit", "url": "https://evil.example/x"},
                {"platform": "amazon", "url": "https://amazon.in/a"},
            ],
        },
        {"slug": "b", "image": "http://evil.example/b.jpg", "links": []},
    ]


def test_cards_use_the_saved_product_and_checked_media():
    project, index = world()
    got = media.cards(answer(["a", "b"]), index, project, Conn(rows()))
    assert [c["slug"] for c in got] == ["a", "b"]
    assert got[0]["price"] == project.currency + "30.00"
    assert got[0]["pack"] == "90GM"
    assert got[0]["image"].endswith("/a/a.jpg")
    assert [link["platform"] for link in got[0]["links"]] == ["blinkit"]
    # Bad saved values never reach the widget, and an empty pack is left out.
    assert "image" not in got[1] and got[1]["links"] == [] and "pack" not in got[1]


def test_cards_are_capped_and_respect_allowed_fields():
    project, index = world()
    many = [f"x{i}" for i in range(6)]
    assert len(media.cards(answer(many), index, project, Conn())) == media.CARD_LIMIT
    project, index = world(prices=False)
    assert "price" not in media.cards(answer(["a"]), index, project, Conn(rows()))[0]


def test_no_cards_for_other_answers_or_foreign_sources():
    project, index = world()
    assert (
        media.cards(answer(["a"], wording="nutrition_label"), index, project, Conn())
        == []
    )
    assert (
        media.cards(answer(["a"]) | {"status": "unavailable"}, index, project, Conn())
        == []
    )
    assert media.cards(answer(["a", "gone"]), index, project, Conn()) == []
    page = {"status": "answered", "sources": [{"name": "P", "slug": "products"}]}
    assert media.cards(page, index, project, Conn()) == []


def test_an_old_database_without_the_media_table_still_answers():
    project, index = world()
    got = media.cards(answer(["a"]), index, project, Conn(broken=True))
    assert got[0]["name"] == "Choco Slice" and got[0]["links"] == []


def test_buy_product_answers_with_that_products_links_only():
    from app.rag.categories import buy_product

    project, index = world()
    index.snapshot = {"synced_at": datetime.now(), "snapshot_id": "x"}
    index.snapshot_id, index.synced_at = "x", "2026-12-22T00:00:00+00:00"
    conn = Conn(rows())
    got = buy_product("where can I buy Choco Slice", index, project, "auto", conn)
    assert got["wording"] == "buy_links" and got["sources"][0]["slug"] == "a"
    assert "Blinkit" in got["answer"] and "Zepto" not in got["answer"]
    assert "http" not in got["answer"]
    none = buy_product("where can I buy Berry Roll", index, project, "auto", conn)
    assert "don't have" in none["answer"]
    # No product named, nothing selected: the general shop answer handles it.
    assert buy_product("where can I buy", index, project, "auto", conn) is None
    kept = SimpleNamespace(slugs=("a",))
    assert buy_product("isko kahan se kharidu", index, project, "auto", conn, kept)
    assert buy_product("isko kahan se kharidu", index, project, "auto", conn) is None


def test_product_picture_returns_that_product_with_its_saved_picture():
    from app.rag.categories import product_picture

    project, index = world()
    index.snapshot = {"synced_at": datetime.now(), "snapshot_id": "x"}
    index.snapshot_id, index.synced_at = "x", "2026-12-22T00:00:00+00:00"
    conn = Conn(rows())
    got = product_picture("photo of Choco Slice", index, project, "auto", conn)
    assert got["wording"] == "product_picture" and got["sources"][0]["slug"] == "a"
    assert got["answer"] == "Here is Choco Slice."
    # A product with no usable saved picture says so instead of pretending.
    none = product_picture("photo of Berry Roll", index, project, "auto", conn)
    assert "don't have a picture" in none["answer"]
    # Not a picture request, or no product named and none kept.
    assert product_picture("Choco Slice price", index, project, "auto", conn) is None
    assert product_picture("show me a picture", index, project, "auto", conn) is None
    kept = SimpleNamespace(slugs=("a",))
    assert product_picture("iski photo", index, project, "auto", conn, kept)


def test_other_shop_question_is_answered_honestly_not_refused_as_an_order():
    from app.privacy import action_only
    from app.rag.categories import other_shop
    from app.rag.site import permitted

    project, index = world()
    index.snapshot = {"synced_at": datetime.now(), "snapshot_id": "x"}
    index.snapshot_id, index.synced_at = "x", "2026-12-22T00:00:00+00:00"
    index.sections = lambda: []
    for question in (
        "can i buy this product in flipkart",
        "is it available on Amazon?",
        "flipkart par milega kya",
    ):
        got = other_shop(question, index, project, "auto")
        assert got and got["status"] == "answered", question
        assert "don't have" in got["answer"] or "nahi" in got["answer"]
        assert (
            "Blinkit, Zepto and Instamart" in got["answer"]
            or "Blinkit" in got["answer"]
        )
    # The privacy rule no longer calls "buy ... on a shop" an order.
    assert permitted("can i buy this product in flipkart")
    assert not action_only("can i buy this product in flipkart")
    # A real order request is still refused.
    assert not permitted("place an order for 2 cakes")
    # No other shop named, or no buying wording: left to other handlers.
    assert other_shop("where can I buy", index, project, "auto") is None
    assert other_shop("flipkart", index, project, "auto") is None
