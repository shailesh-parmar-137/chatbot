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
    assert response.json() == {"detail": "Catalog temporarily unavailable."}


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
    assert response.json() == {"detail": "Catalog temporarily unavailable."}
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
    assert response.json() == {"detail": "Catalog temporarily unavailable."}


@pytest.mark.anyio
async def test_only_enabled_languages_are_offered(profile, client, monkeypatch):
    project = profile.project.model_copy(update={"languages": ["hi", "hinglish"]})
    monkeypatch.setattr("app.main.current_profile", lambda: Profile(project, 5))
    page = (await client.get("/panel?project=winkies")).text
    assert (
        'value="auto"' in page and 'value="hi"' in page and 'value="hinglish"' in page
    )
    assert 'value="en"' not in page


@pytest.mark.anyio
async def test_offered_choice_is_bound_to_context(profile, client, monkeypatch):
    from uuid import uuid4

    from app import main
    from app.projects import Scope

    snapshot = uuid4()
    ask = Mock(
        return_value={
            "snapshot_id": str(snapshot),
            "sources": [{"slug": "vanilla"}, {"slug": "choco"}],
        }
    )
    monkeypatch.setattr(main, "ask", ask)
    data = {"question": "Novo ki price?", "language": "hi", "project_id": "winkies"}
    response = await client.post("/v1/chat", json=data)
    assert response.status_code == 200
    options = response.json()["sources"]
    assert options[0]["token"] != options[1]["token"]
    choice = {"snapshot_id": str(snapshot), **options[1]}
    followup = data | {"choice": choice}
    ask.return_value = {"status": "answered", "sources": [{"slug": "choco"}]}
    response = await client.post("/v1/chat", json=followup)
    assert response.status_code == 200
    ask.assert_called_with(
        profile.project,
        data["question"],
        "hi",
        selected_slug="choco",
        selected_snapshot=snapshot,
    )
    ask.reset_mock()
    for extra, code in [
        ({"project_id": "other"}, 404),
        ({"question": "Novo pack?"}, 409),
        ({"language": "auto"}, 409),
        ({"choice": dict(choice, slug="vanilla")}, 409),
        ({"choice": dict(choice, snapshot_id=str(uuid4()))}, 409),
        ({"choice": dict(choice, token=None)}, 409),
    ]:
        assert (
            await client.post("/v1/chat", json=followup | extra)
        ).status_code == code
    for changed in [
        Profile(profile.project, 2),
        Profile(
            profile.project.model_copy(
                update={"scope": Scope(tenant_id="other", project_id="winkies")}
            ),
            1,
        ),
    ]:
        monkeypatch.setattr(main, "current_profile", lambda: changed)
        assert (await client.post("/v1/chat", json=followup)).status_code == 409
    ask.assert_not_called()


@pytest.mark.anyio
async def test_valid_choice_expires_after_catalog_replacement(
    profile, client, monkeypatch
):
    from uuid import uuid4

    from app.choices import choice_token

    old = uuid4()
    monkeypatch.setattr("app.chat.session", nullcontext)
    monkeypatch.setattr("app.chat.store.active", lambda *_: {"snapshot_id": uuid4()})
    provider = Mock()
    monkeypatch.setattr("app.chat.provider_for", provider)
    question = "Novo ki price?"
    choice = {
        "snapshot_id": str(old),
        "slug": "choco",
        "token": choice_token(profile, question, "auto", old, "choco"),
    }
    response = await client.post(
        "/v1/chat",
        json={"question": question, "project_id": "winkies", "choice": choice},
    )
    assert response.status_code == 409
    provider.assert_not_called()


@pytest.mark.anyio
@pytest.mark.parametrize("origin", ["http://127.0.0.1:8010", "http://127.0.0.1:3001"])
async def test_embed_only_returns_public_panel(client, origin):
    response = await client.get(
        "/panel?project=winkies",
        headers={"referer": origin + "/", "sec-fetch-dest": "iframe"},
    )
    assert response.status_code == 200
    assert origin in response.headers["content-security-policy"]
    assert "Winkies" in response.text and 'id="launch"' in response.text
    assert all(
        term not in response.text
        for term in ["synnnc", "ollama", "tenant_id", "embeddinggemma"]
    )


@pytest.mark.anyio
@pytest.mark.parametrize("path", ["/panel?project=winkies", "/", "/health"])
async def test_unapproved_embed_receives_no_project_content(client, path):
    response = await client.get(
        path, headers={"referer": "http://127.0.0.1:3002/", "sec-fetch-dest": "iframe"}
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "Catalog unavailable"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "refs", [[], ["http://[bad"], ["http://localhost:3001/", "http://localhost:3002/"]]
)
async def test_ambiguous_parent_denied(client, refs):
    response = await client.get(
        "/panel?project=winkies",
        headers=[("sec-fetch-dest", "frame"), *(("referer", ref) for ref in refs)],
    )
    assert response.status_code == 403


@pytest.mark.anyio
@pytest.mark.parametrize(
    "extra",
    [
        {"password": "fixture-marker"},
        {"provider": "fixture-marker"},
        {"question": "fixture-marker" * 50},
        {"choice": {"token": "fixture-marker"}},
    ],
)
async def test_validation_errors_never_echo_input(client, monkeypatch, extra, caplog):
    ask = Mock()
    monkeypatch.setattr("app.main.ask", ask)
    response = await client.post(
        "/v1/chat", json={"project_id": "winkies", "question": "Vanilla price"} | extra
    )
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid request"}
    assert "fixture-marker" not in caplog.text
    ask.assert_not_called()


@pytest.mark.anyio
@pytest.mark.parametrize("during", [False, True])
async def test_policy_unavailable_suppresses_answer_and_details(
    profile, client, monkeypatch, caplog, during
):
    failed = RuntimeError("fixture-policy-secret")
    lookup = Mock(side_effect=[profile, failed] if during else [failed])
    ask = Mock(return_value={"sources": [], "answer": "private-value"})
    monkeypatch.setattr("app.main.current_profile", lookup)
    monkeypatch.setattr("app.main.ask", ask)
    response = await client.post(
        "/v1/chat", json={"project_id": "winkies", "question": "Vanilla price"}
    )
    assert response.status_code == 503 and "private-value" not in response.text
    assert "fixture-policy-secret" not in response.text + caplog.text
    assert ask.call_count == int(during)


@pytest.mark.anyio
async def test_operator_reports_are_not_http_routes(client):
    for path in ["/status", "/quality", "/v1/status", "/v1/quality"]:
        assert (await client.get(path)).status_code == 404


@pytest.mark.anyio
async def test_pilot_cannot_enable_synthetic_policies(client, monkeypatch):
    from datetime import UTC, datetime
    from uuid import uuid4

    monkeypatch.setattr("app.chat.session", nullcontext)
    monkeypatch.setattr(
        "app.chat.store.active",
        lambda *_: {"snapshot_id": uuid4(), "synced_at": datetime.now(UTC)},
    )
    provider = Mock()
    monkeypatch.setattr("app.chat.provider_for", provider)
    question = {"project_id": "winkies", "question": "What is the refund policy?"}
    for extra in [
        {"faq": True},
        {"region": "in"},
        {"at": "2026-12-21"},
        {"project_id": "demo"},
    ]:
        response = await client.post("/v1/chat", json=question | extra)
        assert response.status_code == (404 if "project_id" in extra else 422)
    result = (await client.post("/v1/chat", json=question)).json()
    assert result["status"] == "unavailable" and not result["citations"]
    provider.assert_not_called()
    assert (await client.get("/v1/faq")).status_code == 404
    panel = (await client.get("/panel?project=winkies")).text
    assert "Demo handbook" not in panel and "Refund policy" not in panel


@pytest.mark.anyio
@pytest.mark.parametrize(
    "question,language,expected,fragment",
    [
        ("tum kon ho", "auto", "hinglish", "Main Winkies ka AI chatbot hoon"),
        ("Hi, aap kaun hain?", "auto", "hinglish", "Main Winkies"),
        ("तुम कौन हो?", "auto", "hi", "मैं Winkies"),
        ("Who are you?", "auto", "en", "AI chatbot for Winkies"),
        ("tumhara naam kya hai", "en", "en", "AI chatbot for Winkies"),
    ],
)
async def test_profile_introduction(
    client, monkeypatch, question, language, expected, fragment
):
    ask = Mock()
    monkeypatch.setattr("app.main.ask", ask)
    result = (
        await client.post(
            "/v1/chat",
            json={"project_id": "winkies", "question": question, "language": language},
        )
    ).json()
    assert result["status"] == "introduction" and result["show_question"] is True
    assert result["language"] == expected and fragment in result["answer"]
    assert result["sources"] == result["citations"] == []
    ask.assert_not_called()


@pytest.mark.anyio
@pytest.mark.parametrize(
    "question,visible",
    [
        ("Mango cheesecake price", True),
        ("tum kon ho aur cake ki price kya hai?", True),
        ("Refund policy kya hai?", True),
        ("tum kon ho test@example.invalid", False),
        ("otp 123456", False),
    ],
)
async def test_question_visibility_is_separate_from_match(
    client, monkeypatch, question, visible
):
    ask = Mock(return_value={"status": "unavailable", "sources": [], "citations": []})
    monkeypatch.setattr("app.main.ask", ask)
    response = await client.post(
        "/v1/chat", json={"project_id": "winkies", "question": question}
    )
    ask.assert_called_once()
    assert response.json()["show_question"] is visible
    assert question not in response.text


@pytest.mark.anyio
async def test_dialogue_keeps_only_validated_context(client, profile, monkeypatch):
    from datetime import UTC, datetime
    from uuid import uuid4

    from app.conversation import Conversations

    threads = Conversations()
    monkeypatch.setattr("app.main.threads", threads)
    snapshot = {"snapshot_id": uuid4(), "synced_at": datetime.now(UTC)}
    monkeypatch.setattr("app.chat.session", nullcontext)
    monkeypatch.setattr("app.chat.store.active", lambda *_: snapshot)
    monkeypatch.setattr(app.state, "classifier", Mock(), raising=False)
    item = dict(
        status="answered",
        sources=[{"slug": "test"}],
        snapshot_id=str(snapshot["snapshot_id"]),
        citations=[{"source": "Winkies · Staging catalog"}],
    )
    threads.remember(profile, item)
    data = dict(project_id="winkies", language="hi", context=item["context"])

    async def send(question):
        return await client.post("/v1/chat", json=data | {"question": question})

    reply = (await send("thanks")).json()
    assert reply["language"] == "hi" and reply["show_question"]
    assert reply["context"] == item["context"]
    assert reply["status"] == "conversation"
    unrelated = (await send("tell me a joke")).json()
    assert "context" not in unrelated and unrelated["status"] == "unavailable"
    blocked = (await send("Idiot, OTP 123456")).json()
    assert not blocked["show_question"] and "123456" not in str(blocked)
    data["context"] = "z" * 32
    # An unknown handle on a plain question is simply answered as a new question.
    assert (await send("thanks")).status_code == 200
