from contextlib import nullcontext
from unittest.mock import Mock

import httpx
import pytest

from app.access import Profile, Unavailable
from app.main import app
from app.projects import load_project


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def profile(monkeypatch):
    approved = Profile(load_project(), 1)
    monkeypatch.setattr("app.main.current_profile", lambda: approved)
    return approved


@pytest.fixture
async def client(profile):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8010"
    ) as c:
        yield c


@pytest.mark.anyio
async def test_contract(monkeypatch, client):
    collect = Mock()
    monkeypatch.setattr("app.connectors.synnnc.collect", collect)
    monkeypatch.setattr("app.main.session", nullcontext)
    monkeypatch.setattr("app.main.active", lambda *_: None)
    monkeypatch.setattr("app.chat.session", nullcontext)
    monkeypatch.setattr("app.chat.store.active", lambda *_: None)
    c = client
    for path in ["/", "/widget.js", "/panel?project=winkies", "/health"]:
        assert (await c.get(path)).status_code == 200
    data = {"project_id": "winkies", "question": "vanilla cake"}
    for extra, code in [
        ({}, 503),
        ({"project_id": "other"}, 404),
        ({"question": "  "}, 422),
        ({"url": "x"}, 422),
        ({"tenant_id": "other"}, 422),
        ({"provider": "other"}, 422),
    ]:
        assert (await c.post("/v1/chat", json=data | extra)).status_code == code
    assert (await c.post("/sync")).status_code == 404
    assert (await c.post("/v1/sync")).status_code == 404
    collect.assert_not_called()
    for origin, code in [
        (None, 403),
        ("http://localhost:3001", 403),
        ("http://localhost:8010", 503),
    ]:
        headers = {"sec-fetch-site": "same-origin"}
        if origin:
            headers["origin"] = origin
        assert (
            await c.post("/v1/chat", json=data, headers=headers)
        ).status_code == code
    assert (
        await c.post(
            "/v1/chat", json=data, headers={"Origin": "https://invalid.example"}
        )
    ).status_code == 403


@pytest.mark.anyio
async def test_denied_identity_and_sites(client):
    panel = "/panel?project=winkies"
    for path in [
        "/panel",
        "/panel?project=",
        "/panel?project=unknown",
        panel + "&project=other",
    ]:
        response = await client.get(path)
        assert response.status_code == 404
        assert response.json() == {"detail": "Catalog unavailable"}
    for project in [{}, {"project_id": ""}, {"project_id": "other"}]:
        response = await client.post("/v1/chat", json={"question": "price"} | project)
        assert response.status_code == 404
        assert response.json() == {"detail": "Catalog unavailable"}
    for headers in [
        {"origin": "http://localhost:3002"},
        {"host": "other.local:8010"},
        {"referer": "http://localhost:3001.evil/"},
        {"sec-fetch-dest": "iframe"},
    ]:
        response = await client.get(panel, headers=headers)
        assert response.status_code == 403
        assert "Winkies" not in response.text
    response = await client.get(panel, headers={"referer": "http://localhost:3001/"})
    assert response.status_code == 200
    assert "Winkies" in response.text and "Novo Vanilla" in response.text
    csp = response.headers["content-security-policy"]
    assert "http://localhost:3001" in csp and "*" not in csp
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.anyio
@pytest.mark.parametrize("snapshot_changed", [True, False])
async def test_profile_change_and_revocation(
    profile, client, monkeypatch, snapshot_changed
):
    new = profile.project.model_copy(
        update={
            "name": "Demo <Shop>",
            "theme": "#102030",
            "languages": ["en"],
            "show_suggestions": False,
        }
    )
    monkeypatch.setattr("app.main.current_profile", lambda: Profile(new, 2))
    for path in ["/", "/panel?project=winkies"]:
        response = await client.get(path)
        assert "Demo &lt;Shop&gt;" in response.text
        assert "Novo Vanilla" not in response.text and "Hinglish" not in response.text
    assert "--jam:#102030" in (await client.get("/style.css")).text
    data = {"project_id": "winkies", "question": "price", "revision": 2}
    for extra, code in [({"revision": 1}, 404), ({"language": "hi"}, 422)]:
        assert (await client.post("/v1/chat", json=data | extra)).status_code == code

    def disabled():
        raise Unavailable

    def revoke_during_answer(*args):
        monkeypatch.setattr("app.main.current_profile", disabled)
        if snapshot_changed:
            raise ValueError("Snapshot changed during request")
        return {"answer": "private"}

    monkeypatch.setattr("app.main.ask", revoke_during_answer)
    for _ in range(2):
        response = await client.post("/v1/chat", json=data)
        assert response.status_code == 404 and "private" not in response.text
    for path in ["/", "/health", "/panel?project=winkies"]:
        assert (await client.get(path)).status_code == 404


@pytest.mark.anyio
async def test_health_distinguishes_empty_and_damaged(client, monkeypatch):
    from app.store import InvalidSnapshot

    monkeypatch.setattr("app.main.session", nullcontext)
    monkeypatch.setattr("app.main.active", Mock(return_value=None))
    assert (await client.get("/health")).json()["catalog_status"] == "setup_required"
    monkeypatch.setattr("app.main.active", Mock(side_effect=InvalidSnapshot))
    response = await client.get("/health")
    assert response.status_code == 503
    assert "app.knowledge" in response.json()["detail"]


@pytest.mark.anyio
async def test_choice_requires_current_snapshot(client, monkeypatch):
    from uuid import uuid4

    snapshot_id = uuid4()
    monkeypatch.setattr("app.chat.session", nullcontext)
    monkeypatch.setattr(
        "app.chat.store.active", Mock(return_value={"snapshot_id": snapshot_id})
    )
    provider = Mock()
    monkeypatch.setattr("app.chat.provider_for", provider)
    data = {"question": "vanilla price", "project_id": "winkies"}
    for choice, code in [
        ({"slug": "a"}, 422),
        ({"snapshot_id": str(snapshot_id), "slug": "a", "provider": "remote"}, 422),
        ({"snapshot_id": str(uuid4()), "slug": "a"}, 409),
    ]:
        response = await client.post("/v1/chat", json=data | {"choice": choice})
        assert response.status_code == code
    provider.assert_not_called()


@pytest.mark.anyio
@pytest.mark.parametrize("failure", ["mismatch", "unreadable"])
async def test_no_generation_or_source_lookup_on_technical_failure(
    client, monkeypatch, failure
):
    provider = Mock(identity="wrong" if failure == "mismatch" else "expected")
    connector = Mock()
    index = Mock(side_effect=ValueError("corrupt"))
    monkeypatch.setattr("app.chat.session", nullcontext)
    monkeypatch.setattr(
        "app.chat.store.active", Mock(return_value={"embedding_model": "expected"})
    )
    monkeypatch.setattr("app.chat.store.Index", index)
    monkeypatch.setattr("app.chat.provider_for", lambda _: provider)
    monkeypatch.setattr("app.connectors.synnnc.collect", connector)
    response = await client.post(
        "/v1/chat", json={"question": "vanilla details", "project_id": "winkies"}
    )
    assert response.status_code == 503
    if failure == "mismatch":
        assert "rebuild the local index" in response.json()["detail"]
    assert index.call_count == int(failure == "unreadable")
    provider.select.assert_not_called()
    provider.embed.assert_not_called()
    connector.assert_not_called()


@pytest.mark.anyio
async def test_visitor_cannot_override_model_or_destination(client, monkeypatch):
    ask = Mock()
    monkeypatch.setattr("app.main.ask", ask)
    for key, value in [
        ("provider", "unknown"),
        ("model", "x:cloud"),
        ("endpoint", "https://invalid.example"),
    ]:
        response = await client.post(
            "/v1/chat",
            json={"project_id": "winkies", "question": "Vanilla price", key: value},
        )
        assert response.status_code == 422
    ask.assert_not_called()


@pytest.mark.anyio
async def test_local_model_failure_is_temporary(client, monkeypatch):
    from app.providers import ModelUnavailable

    monkeypatch.setattr(
        "app.main.ask", Mock(side_effect=ModelUnavailable("private detail"))
    )
    response = await client.post(
        "/v1/chat", json={"project_id": "winkies", "question": "Vanilla details"}
    )
    assert response.status_code == 503
    assert response.json() == {"detail": "Local model temporarily unavailable."}
