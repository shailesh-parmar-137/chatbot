from typing import Protocol

from app.projects import Models
from app.providers.ollama import Ollama


class Embedder(Protocol):
    @property
    def identity(self) -> str: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class Selector(Protocol):
    def select(self, question: str, excerpts: list[str]) -> int: ...


class Provider(Embedder, Selector, Protocol):
    pass


def provider_for(settings: Models) -> Provider:
    if settings.provider == "ollama":
        return Ollama(settings)
    raise ValueError("Unsupported local provider")
