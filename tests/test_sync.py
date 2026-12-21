import httpx
import pytest

from app.connectors.synnnc import collect
from app.store import validate

PRODUCT = {
    "name": "Novo Vanilla",
    "slug": "novo",
    "status": "active",
    "min_price": "50.00",
}


def page(n, item, total=2):
    return httpx.Response(
        200,
        json={
            "data": {
                "data": [item],
                "total": total,
                "last_page": total,
                "current_page": n,
                "next_page_url": "https://invalid.example/skip",
            }
        },
    )


def test_only_staging_paths_and_clean_fields():
    def route(r):
        assert r.method == "GET" and r.url.host == "api.winkies.synnnc.com"
        assert r.url.scheme == "https"
        if r.url.path.endswith("/get-products"):
            if r.url.params["page"] == "1":
                return page(1, PRODUCT)
            return page(2, dict(PRODUCT, slug="disabled", status="inactive"))
        assert (
            r.url.path.endswith("/get-product-details")
            and r.url.params["slug"] == "novo"
        )
        return httpx.Response(
            200,
            json={
                "data": dict(
                    PRODUCT,
                    private="secret",
                    description="<p>Vanilla cake</p>",
                    model_meta=[{"meta_key": "weight_pack", "meta_value": "50g"}],
                )
            },
        )

    result = collect(httpx.MockTransport(route))
    assert result == [
        {
            "slug": "novo",
            "name": "Novo Vanilla",
            "price": "50.00",
            "pack": "50g",
            "description": "Vanilla cake",
        }
    ]


@pytest.mark.parametrize(
    "failure", ["redirect", "missing", "duplicate", "empty", "truncated"]
)
def test_bad_import(failure):
    def route(r):
        assert r.url.host == "api.winkies.synnnc.com"
        if failure == "redirect":
            return httpx.Response(302, headers={"Location": "https://invalid.example"})
        if failure == "empty":
            return httpx.Response(
                200,
                json={
                    "data": {"data": [], "total": 0, "last_page": 1, "current_page": 1}
                },
            )
        if r.url.path.endswith("/get-products"):
            if failure == "truncated":
                return httpx.Response(
                    200,
                    json={
                        "data": {
                            "data": [PRODUCT],
                            "total": 2,
                            "last_page": 1,
                            "current_page": 1,
                        }
                    },
                )
            return page(int(r.url.params["page"]), PRODUCT)
        if failure == "missing":
            return httpx.Response(404)
        return httpx.Response(200, json={"data": PRODUCT})

    with pytest.raises((ValueError, httpx.HTTPError)):
        collect(httpx.MockTransport(route))


def test_invalid_snapshot():
    doc = {"slug": "abc", "name": "ABC", "price": "", "pack": "", "description": ""}
    for bad in ([], [[0, 0]], [[float("nan"), 1.0]]):
        with pytest.raises(ValueError):
            validate([doc], bad, "one")
    with pytest.raises(ValueError):
        validate([doc, dict(doc, slug="xyz")], [[1, 2], [1]], "one")
    with pytest.raises(ValueError):
        validate([dict(doc, private="test")], [[1, 0]], "one")


def test_zero_price():
    from app.connectors.synnnc import normalize

    item = dict(PRODUCT, min_price=0)
    assert normalize(item, item)["price"] == "0.00"
