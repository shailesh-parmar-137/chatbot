import re
from typing import Protocol

from app.projects import Models
from app.providers.ollama import Ollama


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


def provider_for(settings: Models) -> Provider:
    if settings.provider == "ollama":
        return Ollama(settings)
    raise ValueError("Unsupported local provider")
