from fastapi.testclient import TestClient

from app.main import app


def test_contract(monkeypatch, tmp_path):
    monkeypatch.setenv("RAG_STORAGE", str(tmp_path))
    with TestClient(app, base_url="http://localhost") as c:
        for path in ["/", "/widget.js", "/panel", "/health"]:
            assert c.get(path).status_code == 200
        data = {"project_id": "winkies", "question": "vanilla cake"}
        for extra, code in [
            ({}, 503),
            ({"project_id": "other"}, 404),
            ({"question": "  "}, 422),
            ({"url": "x"}, 422),
        ]:
            assert c.post("/v1/chat", json=data | extra).status_code == code
        assert c.post("/sync").status_code == 404
        assert (
            c.post(
                "/v1/chat", json=data, headers={"Origin": "https://invalid.example"}
            ).status_code
            == 403
        )
