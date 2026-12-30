"""Synthetic staging labels. No real amounts or images in the unit tests."""

import hashlib
from uuid import uuid4

import httpx
import pytest

from app.connectors.synnnc import label_hash
from app.knowledge.nutrition import body, read_reviews, reviewed_sections, unpack

DIGEST = hashlib.sha256(b"fixture").hexdigest()
VALUES = "299.3 34 23 10 7.3 8.2 2.5 - 422 5".split()


def test_transcription_requires_exact_review_and_rechecks_future_imports(tmp_path):
    path = tmp_path / "labels.txt"
    path.write_text("cake " + DIGEST + " " + " ".join(VALUES))
    reviews = read_reviews(path)
    products = [dict(slug="cake", name="Fixture Cake")]
    hashes = {"cake": DIGEST}
    old = list(reviewed_sections(products, hashes, reviews, []))
    assert len(old) == 1
    fingerprint, lines = unpack(old[0])
    assert (
        fingerprint == DIGEST and "Sodium 422 mg" in lines and "Protein 7.3 g" in lines
    )
    assert not any("Trans fat" in line for line in lines)
    assert old == list(reviewed_sections(products, hashes, {}, old))
    assert not list(reviewed_sections(products, {"cake": "b" * 64}, {}, old))
    assert not list(reviewed_sections(products, {}, {}, old))
    with pytest.raises(ValueError):
        list(reviewed_sections(products, {"cake": "b" * 64}, reviews, old))
    with pytest.raises(ValueError):
        unpack(
            old[0].model_copy(update={"body": old[0].body.replace("422 mg", "422 g")})
        )


@pytest.mark.parametrize("invalid", ["-1", "300", "<a>", "1e2", "2.9999", "25"])
def test_invalid_added_sugar(invalid):
    with pytest.raises(ValueError):
        body(VALUES[:3] + [invalid] + VALUES[4:], DIGEST)


def test_only_stage_media_over_https_without_redirects():
    root = "http://api.winkies.synnnc.com/storage/" + str(uuid4()) + "/"
    urls = []

    def fetch(req):
        urls.append(str(req.url))
        assert req.method == "GET"
        if req.url.path.endswith("redirect.png"):
            return httpx.Response(302, headers={"Location": "https://other.invalid/"})
        return httpx.Response(
            200, content=b"fixture", headers={"content-type": "image/jpeg"}
        )

    with httpx.Client(transport=httpx.MockTransport(fetch)) as client:

        def get(url):
            return label_hash(client, {"nutrition_image": [{"url": url}]})

        for url in [
            "https://other.invalid/x.jpg",
            root + "../other.jpg",
            root + "a.jpg?x=1",
            root + "%2fother.jpg",
        ]:
            assert get(url) is None
        assert not urls
        assert get(root + "table.jpg") == DIGEST
        assert urls[0].startswith("https://api.winkies.synnnc.com/storage/")
        with pytest.raises(httpx.HTTPStatusError):
            get(root + "redirect.png")
        assert len(urls) == 2


def test_nutrient_word_typo_is_corrected():
    from app.rag.nutrition import ATTRIBUTES, NUTRIENT_WORDS
    from app.rag.query import correct

    assert correct("cholestreol", NUTRIENT_WORDS) == "cholesterol"
    assert "cholesterol" in ATTRIBUTES


def _rank_world(sugars, shared=False):
    """Three fixture products with reviewed labels and the given total sugar."""
    from datetime import datetime
    from types import SimpleNamespace

    from app.projects import WINKIES, load_project

    project = load_project()
    products, sections = {}, []
    for n, sugar in enumerate(sugars):
        slug = f"p{n}"
        products[slug] = dict(
            slug=slug, name=f"Cake {n}", price="10", pack="", description=""
        )
        digest = (
            DIGEST if shared and n < 2 else hashlib.sha256(slug.encode()).hexdigest()
        )
        values = ["300", "40", sugar, "1", "7", "8", "2", "-", "400", "5"]
        sections.extend(
            reviewed_sections(
                [dict(slug=slug, name=f"Cake {n}")],
                {slug: digest},
                read_reviews_from(slug, digest, values),
                [],
            )
        )
    index = SimpleNamespace(
        scope=WINKIES,
        products=products,
        sections=lambda: sections,
        snapshot={"synced_at": datetime(2026, 12, 29), "snapshot_id": "s"},
        snapshot_id="s",
        synced_at="2026-12-29T00:00:00",
    )
    return project, index


def read_reviews_from(slug, digest, values, tmp=[]):  # noqa: B006
    import tempfile
    from pathlib import Path

    path = Path(tempfile.mkdtemp()) / "labels.txt"
    path.write_text(f"{slug} {digest} " + " ".join(values))
    return read_reviews(path)


@pytest.mark.parametrize(
    "question,first",
    [
        ("give me low suger product", "Cake 1"),
        ("lowest sugar cake", "Cake 1"),
        ("highest sugar product", "Cake 2"),
        ("sabse kam sugar wala cake", "Cake 1"),
    ],
)
def test_lowest_and_highest_follow_the_reviewed_label_values(question, first):
    from app.rag.nutrition import nutrient_rank

    project, index = _rank_world(["20", "5", "30"])
    got = nutrient_rank(question, index, project, None, "auto")
    assert got["wording"] == "nutrient_rank" and got["sources"][0]["name"] == first
    assert "healthy" not in got["answer"].lower()
    assert got["card_notes"][got["sources"][0]["slug"]].endswith("g per 100 g")
    assert len(got["sources"]) == len(got["citations"]) == 3


@pytest.mark.parametrize(
    "question",
    [
        "sugar in cake 1",
        "low sugar cake 1",
        "sugar free cake",
        "no sugar cake",
        "sugar",
        "low price cake",
        "low and high sugar",
        "lowest sugar under 100",
    ],
)
def test_other_nutrition_questions_are_not_taken_over(question):
    from app.rag.nutrition import nutrient_rank

    project, index = _rank_world(["20", "5", "30"])
    assert nutrient_rank(question, index, project, None, "auto") is None


def test_a_shared_label_is_stated_and_one_label_is_not_enough_to_rank():
    from app.rag.nutrition import nutrient_rank

    project, index = _rank_world(["20", "5", "30"], shared=True)
    got = nutrient_rank("lowest sugar cake", index, project, None, "auto")
    assert "same label" in got["answer"].splitlines()[0]
    project, index = _rank_world(["20"])
    assert nutrient_rank("lowest sugar cake", index, project, None, "auto") is None
