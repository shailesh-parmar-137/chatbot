import os
import re
from typing import Protocol

from app import envfile
from app.projects import Models
from app.providers.ollama import Ollama
from app.providers.openai_compatible import OpenAICompatible


class Embedder(Protocol):
    @property
    def identity(self) -> str: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class IntentClassifier(Protocol):
    @property
    def embedding(self) -> str: ...
    def classify(self, vector: list[float]) -> tuple[str, float]: ...


class Selector(Protocol):
    def select(self, question: str, excerpts: list[str]) -> int: ...


class Provider(Embedder, Selector, Protocol):
    def choose_faq(self, question: str, titles: list[str]) -> int: ...

    @property
    def answer_identity(self) -> str: ...


def compatible(stored: str, current: str) -> bool:
    # Before phase 009 only local EmbeddingGemma was used for snapshots.
    if re.fullmatch(r"embeddinggemma:[0-9a-f]{64}", stored):
        stored = "ollama/embedding/embeddinggemma:latest@" + stored.split(":")[1]
    return stored == current


def env_models(settings: Models) -> Models:
    """CHATBOT_PROVIDER=openai_compatible switches every caller at once. Unset means unchanged."""
    envfile.load()
    if os.environ.get("CHATBOT_PROVIDER", "ollama") == "ollama":
        return settings
    if os.environ["CHATBOT_PROVIDER"] != "openai_compatible":
        raise ValueError("Unsupported provider")
    names = ("CHATBOT_BASE_URL", "CHATBOT_CHAT_MODEL", "CHATBOT_EMBEDDING_MODEL")
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        raise ValueError("Set " + ", ".join(missing))
    return Models(
        provider="openai_compatible",
        base_url=os.environ["CHATBOT_BASE_URL"],
        chat=os.environ["CHATBOT_CHAT_MODEL"],
        embedding=os.environ["CHATBOT_EMBEDDING_MODEL"],
        embedding_base_url=os.environ.get("CHATBOT_EMBEDDING_BASE_URL") or None,
    )


def provider_for(settings: Models) -> Provider:
    settings = env_models(settings)
    if settings.provider == "ollama":
        return Ollama(settings)
    return OpenAICompatible(settings)
