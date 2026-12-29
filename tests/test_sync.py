from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from app import store, sync
from app.connectors import CatalogBatch, Counts
from app.connectors.synnnc import collect
from app.projects import load_project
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
    assert result.counts == Counts(2, 2, 1)
    assert result.products == [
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
            if failure == "missing":
                return page(1, PRODUCT, total=1)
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


def test_two_pages_five_records_only_four_details():
    calls = []

    def route(request):
        assert request.method == "GET"
        url = request.url
        assert url.scheme == "https" and url.host == "api.winkies.synnnc.com"
        if url.path == "/api/v1/product-management/get-products":
            n = int(url.params["page"])
            calls.append(n)
            rows = [
                dict(PRODUCT, slug=str(i), status="inactive" if i == 2 else "active")
                for i in ([1, 2, 3] if n == 1 else [4, 5])
            ]
            return httpx.Response(
                200,
                json={
                    "data": {
                        "data": rows,
                        "total": 5,
                        "last_page": 2,
                        "current_page": n,
                        "next_page_url": "https://invalid.example/forbidden",
                    }
                },
            )
        assert url.path == "/api/v1/product-management/get-product-details"
        slug = url.params["slug"]
        calls.append(slug)
        return httpx.Response(
            200, json={"data": dict(PRODUCT, slug=slug, internal_notes="private")}
        )

    batch = collect(httpx.MockTransport(route))
    assert calls == [1, 2, "1", "3", "4", "5"]
    assert batch.counts == Counts(2, 5, 1)
    assert batch.counts.accepted == 4
    assert [p["slug"] for p in batch.products] == ["1", "3", "4", "5"]
    assert all(p["pack"] == "" and "internal_notes" not in p for p in batch.products)


@pytest.mark.parametrize(
    "change",
    [
        {"total": 3},
        {"last_page": 1},
        {"current_page": 1},
        {"current_page": True},
        {"total": 2.0},
        {"data": [PRODUCT]},
        {"data": [{"status": "active"}]},
        {"data": [dict(PRODUCT, slug="x", status="unknown")]},
        {"data": {}},
    ],
)
def test_inconsistent_list_stops_before_any_details(change):
    requests = []

    def route(request):
        assert request.url.path.endswith("/get-products")
        requests.append(request.url.params["page"])
        if len(requests) == 1:
            return page(1, PRODUCT)
        data = page(2, dict(PRODUCT, slug="next")).json()["data"]
        return httpx.Response(200, json={"data": data | change})

    with pytest.raises(ValueError):
        collect(httpx.MockTransport(route))
    assert requests == ["1", "2"]


@pytest.mark.parametrize(
    "failure,reason",
    [
        ("redirect", "redirect"),
        ("timeout", "timeout"),
        ("certificate", "connection"),
        ("bad_json", "invalid_catalog"),
        ("bad_envelope", "invalid_catalog"),
        ("missing", "http_status"),
        ("slug", "invalid_catalog"),
        ("status", "invalid_catalog"),
        ("name", "invalid_catalog"),
        ("metadata", "invalid_catalog"),
        ("price", "invalid_catalog"),
        ("pack", "invalid_catalog"),
        ("interrupted", "interrupted"),
    ],
)
def test_cli_failure_redacts_and_prevents_publication(
    failure, reason, monkeypatch, capsys
):
    def route(request):
        if request.url.path.endswith("/get-products"):
            return page(1, PRODUCT, total=1)
        assert request.url.host == "api.winkies.synnnc.com"
        if failure == "redirect":
            return httpx.Response(
                302, headers={"Location": "https://invalid.example/private"}
            )
        if failure == "timeout":
            raise httpx.ReadTimeout("private")
        if failure == "certificate":
            raise httpx.ConnectError("certificate verify failed: private")
        if failure == "interrupted":
            raise KeyboardInterrupt
        if failure == "missing":
            return httpx.Response(404, text="private")
        if failure == "bad_json":
            return httpx.Response(200, text="private")
        if failure == "bad_envelope":
            return httpx.Response(200, json={"data": ["private"]})
        change = {
            "slug": {"slug": "private"},
            "status": {"status": "inactive"},
            "name": {"name": " "},
            "metadata": {"model_meta": [1]},
            "price": {"min_price": -1},
            "pack": {"weight_pack": {}},
        }[failure]
        return httpx.Response(200, json={"data": PRODUCT | change})

    profile = SimpleNamespace(project=load_project())
    failed, publish, provider = Mock(), Mock(), Mock()
    monkeypatch.setattr(sync, "current_profile", Mock(return_value=profile))
    monkeypatch.setattr(
        sync, "connector_for", lambda _: lambda: collect(httpx.MockTransport(route))
    )
    monkeypatch.setattr(sync, "provider_for", Mock(return_value=provider))
    monkeypatch.setattr(store, "begin_run", Mock(return_value=7))
    monkeypatch.setattr(store, "fail_run", failed)
    monkeypatch.setattr(store, "publish", publish)
    with pytest.raises(SystemExit) as exc:
        sync.main([])
    assert exc.value.code == 1
    output = capsys.readouterr()
    assert not output.out and output.err == f"Sync failed (collect/{reason}).\n"
    failed.assert_called_once_with(
        profile.project.scope, 7, "collect", reason=reason, counts=None
    )
    provider.embed.assert_not_called()
    publish.assert_not_called()


@pytest.mark.parametrize(
    "counts", [Counts(0, 1, 0), Counts(2, 1, 0), Counts(1, 2, 0), Counts(1, 1, -1)]
)
def test_connector_cannot_report_inconsistent_counts(counts):
    with pytest.raises(ValueError):
        CatalogBatch([PRODUCT], counts)


def test_history_never_starts_a_sync(monkeypatch, capsys):
    profile = SimpleNamespace(project=load_project())
    monkeypatch.setattr(sync, "current_profile", Mock(return_value=profile))
    connector, provider = Mock(), Mock()
    monkeypatch.setattr(sync, "connector_for", connector)
    monkeypatch.setattr(sync, "provider_for", provider)
    monkeypatch.setattr(store, "recent_runs", Mock(return_value=[]))
    sync.main(["--history"])
    assert capsys.readouterr().out == "No sync runs.\n"
    connector.assert_not_called()
    provider.assert_not_called()


def test_manual_success_reports_verified_counts(monkeypatch, capsys):
    project = load_project()
    batch = CatalogBatch(
        [
            dict(slug=str(n), name="Vanilla", price="10", pack="", description="")
            for n in range(4)
        ],
        Counts(2, 5, 1),
    )
    provider = Mock(identity="local")
    provider.embed.return_value = [[1, 0]] * 4
    monkeypatch.setattr(
        sync, "current_profile", Mock(return_value=SimpleNamespace(project=project))
    )
    monkeypatch.setattr(sync, "connector_for", lambda _: lambda: batch)
    monkeypatch.setattr(sync, "provider_for", Mock(return_value=provider))
    monkeypatch.setattr(store, "begin_run", Mock(return_value=4))
    publish = Mock()
    monkeypatch.setattr(store, "publish", publish)
    # Pictures and shop links refresh after a sync. The test must not reach the network.
    monkeypatch.setattr(
        sync.media,
        "refresh",
        Mock(
            return_value={
                "0": {"image": "", "links": [{}]},
                "1": {"image": "", "links": []},
            }
        ),
    )
    sync.main([])
    assert capsys.readouterr().out == (
        "Published pages=2 fetched=5 skipped=1 accepted=4\nMedia 2 products, 1 with links\n"
    )

    publish.assert_called_once_with(
        project.scope,
        4,
        batch.products,
        provider.embed.return_value,
        "local",
        counts=batch.counts,
    )


def test_a_failed_media_refresh_never_undoes_the_published_catalog(monkeypatch, capsys):
    project = load_project()
    batch = CatalogBatch(
        [dict(slug="0", name="Vanilla", price="10", pack="", description="")],
        Counts(1, 1, 0),
    )
    provider = Mock(identity="local")
    provider.embed.return_value = [[1, 0]]
    monkeypatch.setattr(
        sync, "current_profile", Mock(return_value=SimpleNamespace(project=project))
    )
    monkeypatch.setattr(sync, "connector_for", lambda _: lambda: batch)
    monkeypatch.setattr(sync, "provider_for", Mock(return_value=provider))
    monkeypatch.setattr(store, "begin_run", Mock(return_value=4))
    publish = Mock()
    monkeypatch.setattr(store, "publish", publish)
    monkeypatch.setattr(sync.media, "refresh", Mock(side_effect=RuntimeError("down")))
    sync.main([])
    out = capsys.readouterr().out
    assert "Published" in out and "Media not refreshed" in out
    publish.assert_called_once()
