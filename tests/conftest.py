import os

import pytest

# Tests must never read the developer's real .env (it may select a remote provider).
os.environ["CHATBOT_ENV_FILE"] = "off"

from app.rag import plans  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_wording_cache(monkeypatch):
    for name in list(os.environ):
        if name.startswith("CHATBOT_") and name not in {
            "CHATBOT_ENV_FILE",
            "CHATBOT_WARMUP",
        }:
            monkeypatch.delenv(name)
    plans.NATURAL.clear()
    yield
    plans.NATURAL.clear()


@pytest.fixture(autouse=True)
def _no_rate_limit(monkeypatch):
    """Tests ask many questions from one address. The limit itself is tested on its own."""
    from app import ratelimit

    monkeypatch.setenv("CHATBOT_RATE_PER_MINUTE", "0")
    monkeypatch.setenv("CHATBOT_RATE_GLOBAL", "0")
    monkeypatch.setenv("CHATBOT_MODEL_PER_MINUTE", "0")
    ratelimit.reset()
