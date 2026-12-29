import json

import httpx
import pytest

from app.projects import Models
from app.provider import provider_for
from app.providers import ModelUnavailable
from app.providers import openai_compatible as module
from app.providers.ollama import Ollama
from app.providers.openai_compatible import OpenAICompatible

SECRET = "sk-test-secret-123"


def models(**changes):
    values = dict(
        provider="openai_compatible",
        base_url="https://api.example.com/v1",
        chat="some-chat",
        embedding="some-embed",
    )
    return Models(**(values | changes))


def provider(handler, monkeypatch, key=SECRET):
    if key:
        monkeypatch.setenv("CHATBOT_API_KEY", key)
    else:
        monkeypatch.delenv("CHATBOT_API_KEY", raising=False)
    made = OpenAICompatible(models())
    made.transport = httpx.MockTransport(handler)
    return made


def completion(text, finish="stop"):
    return {"choices": [{"message": {"content": text}, "finish_reason": finish}]}


def test_default_provider_is_unchanged(monkeypatch):
    for name in ("CHATBOT_PROVIDER", "CHATBOT_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    local = Models(provider="ollama", embedding="embeddinggemma", chat="llama3.2")
    assert type(provider_for(local)) is Ollama


def test_environment_switches_every_caller(monkeypatch):
    monkeypatch.setenv("CHATBOT_PROVIDER", "openai_compatible")
    monkeypatch.setenv("CHATBOT_BASE_URL", "https://api.example.com/v1")
    monkeypatch.setenv("CHATBOT_CHAT_MODEL", "chat-x")
    monkeypatch.setenv("CHATBOT_EMBEDDING_MODEL", "embed-x")
    local = Models(provider="ollama", embedding="embeddinggemma", chat="llama3.2")
    chosen = provider_for(local)
    assert type(chosen) is OpenAICompatible and chosen.chat == "chat-x"
    monkeypatch.delenv("CHATBOT_BASE_URL")
    with pytest.raises(ValueError, match="CHATBOT_BASE_URL"):
        provider_for(local)


@pytest.mark.parametrize(
    "changes",
    [
        {"base_url": "http://api.example.com/v1"},  # plain http off this machine
        {"base_url": "https://user:pw@api.example.com/v1"},
        {"base_url": "https://api.example.com/v1?key=abc"},
        {"base_url": None},
        {"chat": "bad name; rm"},
    ],
)
def test_unsafe_settings_are_rejected(changes):
    with pytest.raises(ValueError):
        models(**changes)


def test_local_http_is_allowed_and_ollama_stays_strict():
    assert models(base_url="http://localhost:11434/v1")
    with pytest.raises(ValueError):
        Models(provider="ollama", embedding="other", chat="llama3.2")
    with pytest.raises(ValueError):
        Models(provider="ollama", embedding="embeddinggemma", chat="gpt-9")


def test_chat_uses_json_schema_and_returns_a_checked_choice(monkeypatch):
    seen = []

    def handler(request):
        seen.append(
            (
                request.url.path,
                request.headers["authorization"],
                json.loads(request.content),
            )
        )
        return httpx.Response(200, json=completion('{"index": 1}'))

    result = provider(handler, monkeypatch).choose_section("q", ["a", "b"])
    path, auth, body = seen[0]
    assert result == 1 and path == "/v1/chat/completions" and auth == "Bearer " + SECRET
    assert body["response_format"]["type"] == "json_schema" and body["temperature"] == 0
    assert SECRET not in json.dumps(body)


def test_json_schema_rejection_falls_back_to_json_object(monkeypatch):
    kinds = []

    def handler(request):
        body = json.loads(request.content)
        kinds.append(body["response_format"]["type"])
        if body["response_format"]["type"] == "json_schema":
            return httpx.Response(400, json={"error": "unsupported"})
        return httpx.Response(200, json=completion('{"index": 0}'))

    assert provider(handler, monkeypatch).choose_faq("q", ["a"]) == 0
    assert kinds == ["json_schema", "json_object"]


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(429, json={"error": "rate limited"}),
        httpx.Response(500, text="boom"),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=completion('{"index": 0}', finish="length")),
        httpx.Response(200, json=completion('{"index": 5}')),
        httpx.Response(200, json={"choices": []}),
    ],
)
def test_every_failure_is_model_unavailable(monkeypatch, response):
    with pytest.raises(ModelUnavailable):
        provider(lambda request: response, monkeypatch).choose_section("q", ["a"])


def test_embeddings_are_batched_ordered_and_checked(monkeypatch):
    calls = []

    def handler(request):
        batch = json.loads(request.content)["input"]
        calls.append(len(batch))
        rows = [
            {"index": i, "embedding": [float(len(t)), 1.0]} for i, t in enumerate(batch)
        ]
        return httpx.Response(200, json={"data": rows[::-1]})

    texts = ["a" * (n + 1) for n in range(70)]
    monkeypatch.setenv("CHATBOT_EMBED_PER_MINUTE", "0")
    vectors = provider(handler, monkeypatch).embed(texts)
    assert calls == [64, 6]
    assert [v[0] for v in vectors] == [float(len(t)) for t in texts]


def test_embedding_count_mismatch_fails(monkeypatch):
    handler = lambda request: httpx.Response(  # noqa: E731
        200, json={"data": [{"index": 0, "embedding": [1.0, 0.0]}]}
    )
    with pytest.raises(ModelUnavailable):
        provider(handler, monkeypatch).embed(["a", "b"])


def test_key_never_appears_in_identity_or_settings(monkeypatch):
    made = provider(lambda r: httpx.Response(200, json={}), monkeypatch)
    shown = " ".join(
        [made.identity, made.answer_identity, json.dumps(models().model_dump())]
    )
    assert SECRET not in shown and "api.example.com" in shown


def test_remote_host_without_a_key_makes_no_request(monkeypatch):
    def handler(request):
        raise AssertionError("must not be called")

    with pytest.raises(ModelUnavailable):
        provider(handler, monkeypatch, key=None).choose_section("q", ["a"])


def test_redirects_are_not_followed(monkeypatch):
    def handler(request):
        return httpx.Response(302, headers={"location": "https://evil.example/x"})

    with pytest.raises(ModelUnavailable):
        provider(handler, monkeypatch).choose_section("q", ["a"])


def test_env_file_is_read_safely(tmp_path, monkeypatch):
    from app import envfile

    path = tmp_path / ".env"
    path.write_text(
        "# comment\nCHATBOT_BASE_URL='https://x.example/v1'\nCHATBOT_API_KEY=abc\n"
        "PATH=/evil\nCHATBOT_CHAT_MODEL=\n$(touch /tmp/pwned)\n",
        encoding="utf-8",
    )
    for name in ("CHATBOT_BASE_URL", "CHATBOT_API_KEY", "CHATBOT_CHAT_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CHATBOT_API_KEY", "from-real-env")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    envfile.load(path)
    import os

    assert os.environ["CHATBOT_BASE_URL"] == "https://x.example/v1"
    assert os.environ["CHATBOT_API_KEY"] == "from-real-env"  # real env wins
    assert (
        os.environ["PATH"] == "/usr/bin:/bin" and "CHATBOT_CHAT_MODEL" not in os.environ
    )


def test_embeddings_without_an_index_field_keep_input_order(monkeypatch):
    def handler(request):
        batch = json.loads(request.content)["input"]
        rows = [
            {"embedding": [float(len(t)), 1.0]} for t in batch
        ]  # Gemini omits "index"
        return httpx.Response(200, json={"data": rows})

    vectors = provider(handler, monkeypatch).embed(["a", "bb", "ccc"])
    assert [v[0] for v in vectors] == [1.0, 2.0, 3.0]


def test_embeddings_wait_out_a_rate_limit_but_chat_does_not(monkeypatch):
    waits = []
    monkeypatch.setattr("app.providers.openai_compatible.time.sleep", waits.append)
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if "embeddings" in request.url.path and calls["n"] < 3:
            return httpx.Response(429, json={"error": "slow down"})
        if "embeddings" in request.url.path:
            return httpx.Response(200, json={"data": [{"embedding": [1.0, 0.0]}]})
        return httpx.Response(429, json={"error": "slow down"})

    made = provider(handler, monkeypatch)
    monkeypatch.setattr(OpenAICompatible, "patient", True)
    assert made.embed(["a"]) == [[1.0, 0.0]] and len(waits) == 2
    calls["n"] = 0
    with pytest.raises(ModelUnavailable):
        made.choose_section("q", ["a"])
    assert len(waits) == 2  # chat did not wait


def test_live_service_never_sleeps_through_a_rate_limit(monkeypatch):
    waits = []
    monkeypatch.setattr("app.providers.openai_compatible.time.sleep", waits.append)
    monkeypatch.setattr(OpenAICompatible, "patient", False)
    made = provider(lambda r: httpx.Response(429, json={"error": "slow"}), monkeypatch)
    with pytest.raises(ModelUnavailable):
        made.embed(["a"])
    assert waits == []


def test_a_short_provider_spike_is_retried_quickly(monkeypatch):
    waits = []
    monkeypatch.setattr("app.providers.openai_compatible.time.sleep", waits.append)
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, json={"error": "high demand"})
        return httpx.Response(200, json=completion('{"index": 0}'))

    assert provider(handler, monkeypatch).choose_faq("q", ["a"]) == 0
    assert waits == [1, 1]


def test_chat_and_embeddings_can_use_two_vendors_with_their_own_keys(monkeypatch):
    seen = []

    def handler(request):
        seen.append((request.url.host, request.headers["authorization"]))
        if request.url.path.endswith("/embeddings"):
            return httpx.Response(200, json={"data": [{"embedding": [1.0, 0.0]}]})
        return httpx.Response(200, json=completion('{"index": 0}'))

    monkeypatch.setenv("CHATBOT_API_KEY", "chat-key")
    monkeypatch.setenv("CHATBOT_EMBEDDING_API_KEY", "embed-key")
    made = OpenAICompatible(
        models(
            base_url="https://chat.example.com/v1",
            embedding_base_url="https://embed.example.com/v1",
        )
    )
    made.transport = httpx.MockTransport(handler)
    made.embed(["a"])
    made.choose_faq("q", ["a"])
    assert seen == [
        ("embed.example.com", "Bearer embed-key"),
        ("chat.example.com", "Bearer chat-key"),
    ]
    assert (
        "embed.example.com" in made.identity
        and "chat.example.com" in made.answer_identity
    )


def test_embedding_vendor_never_receives_the_chat_key(monkeypatch):
    monkeypatch.setenv("CHATBOT_API_KEY", "chat-key")
    monkeypatch.delenv("CHATBOT_EMBEDDING_API_KEY", raising=False)
    made = OpenAICompatible(models(embedding_base_url="https://embed.example.com/v1"))
    made.transport = httpx.MockTransport(lambda r: pytest.fail("no request expected"))
    with pytest.raises(ModelUnavailable):
        made.embed(["a"])


@pytest.fixture(autouse=True)
def fresh_cache():
    module._cache.clear()
    yield
    module._cache.clear()


def counting(monkeypatch):
    calls = []

    def handler(request):
        batch = json.loads(request.content)["input"]
        calls.append(batch)
        return httpx.Response(
            200, json={"data": [{"embedding": [float(len(t)), 0.5]} for t in batch]}
        )

    return provider(handler, monkeypatch), calls


def test_same_question_costs_one_api_call(monkeypatch, fresh_cache):
    made, calls = counting(monkeypatch)
    first = made.embed(["tea cake price"])
    again = made.embed(["tea cake price"])
    assert first == again and len(calls) == 1
    made.embed(["tea cake pack"])
    assert len(calls) == 2


def test_batches_and_long_texts_are_not_cached(monkeypatch, fresh_cache):
    made, calls = counting(monkeypatch)
    made.embed(["a", "b"])
    made.embed(["a", "b"])
    made.embed(["x" * 400])
    made.embed(["x" * 400])
    assert len(calls) == 4 and not module._cache


def test_cache_is_bounded_hashed_and_model_specific(monkeypatch, fresh_cache):
    monkeypatch.setattr(module, "CACHE_SIZE", 3)
    made, calls = counting(monkeypatch)
    for text in ("a", "b", "c", "d"):
        made.embed([text])
    assert len(module._cache) == 3
    made.embed(["a"])  # evicted, so a new call
    assert len(calls) == 5
    assert all(isinstance(key, bytes) and len(key) == 32 for key in module._cache)
    assert b"tea" not in b"".join(module._cache)
    other = OpenAICompatible(models(embedding="another-embed"))
    other.transport = made.transport
    other.embed(["d"])
    assert len(calls) == 6  # another model never reuses this vector


def test_case_spacing_and_trailing_punctuation_share_one_cache_entry(monkeypatch):
    made, calls = counting(monkeypatch)
    made.embed(["Tea Cake  price?"])
    made.embed(["tea cake price"])
    made.embed(["tea cake price!"])
    assert len(calls) == 1


def test_bulk_embedding_paces_itself_but_live_questions_do_not(monkeypatch):
    import time

    from app.providers import openai_compatible as oc

    clock = [1000.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        clock[0] += seconds

    monkeypatch.setattr(time, "sleep", sleep)
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(oc, "_sent", oc.deque())
    monkeypatch.setenv("CHATBOT_EMBED_PER_MINUTE", "64")

    class Provider(oc.OpenAICompatible):
        def __init__(self, patient):
            self.patient = patient
            self.model = "m"

        def _post(self, path, body, retries=0, spikes=2, embedding=False):
            return {"data": [{"embedding": [0.0]} for _ in body["input"]]}

    Provider(True)._embed_remote(["x"] * 16)
    Provider(True)._embed_remote(["x"] * 16)
    assert sleeps == []  # 32 of 64 per minute
    Provider(True)._embed_remote(["x"] * 48)
    assert sleeps and sum(sleeps) >= 59  # waited for the window to clear
    sleeps.clear()
    Provider(False)._embed_remote(["x"] * 200)
    assert sleeps == []
