from contextlib import nullcontext

import httpx
import pytest

from app.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_contract(monkeypatch):
    monkeypatch.setattr("app.main.session", nullcontext)
    monkeypatch.setattr("app.main.active", lambda *_: None)
    monkeypatch.setattr("app.chat.session", nullcontext)
    monkeypatch.setattr("app.chat.store.active", lambda *_: None)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        for path in ["/", "/widget.js", "/panel", "/health"]:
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
        assert (
            await c.post(
                "/v1/chat", json=data, headers={"Origin": "https://invalid.example"}
            )
        ).status_code == 403
