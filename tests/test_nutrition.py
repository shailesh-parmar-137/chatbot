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
