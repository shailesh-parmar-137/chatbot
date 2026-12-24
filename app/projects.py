"""Trusted deployment configuration. A browser can only confirm the selected ID."""

import os
import re
import tomllib
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.privacy import require_public

Identifier = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]


class Settings(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )


class Scope(Settings):
    tenant_id: Identifier
    project_id: Identifier


OLLAMA_CHAT = {"llama3.2", "llama3.2:latest", "qwen3:4b"}
MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}$")


class Models(Settings):
    provider: Literal["ollama", "openai_compatible"]
    embedding: str
    chat: str
    base_url: str | None = None
    # Optional second endpoint for embeddings, e.g. chat on Grok/Groq and search on Gemini.
    embedding_base_url: str | None = None

    @model_validator(mode="after")
    def approved(self):
        if self.provider == "ollama":
            if (
                self.embedding != "embeddinggemma"
                or self.chat not in OLLAMA_CHAT
                or self.base_url is not None
                or self.embedding_base_url is not None
            ):
                raise ValueError("Model is not approved")
            return self
        if not (MODEL_NAME.match(self.embedding) and MODEL_NAME.match(self.chat)):
            raise ValueError("Invalid model name")
        for url in (
            self.base_url or "",
            self.embedding_base_url or self.base_url or "",
        ):
            parts = urlsplit(url)
            local = parts.hostname in {"127.0.0.1", "localhost", "::1"}
            if (
                parts.scheme not in ({"https", "http"} if local else {"https"})
                or not parts.hostname
                or parts.username
                or parts.password
                or parts.query
                or parts.fragment
            ):
                raise ValueError("Invalid base URL")
        return self


Text = Annotated[str, Field(min_length=1, max_length=240, pattern=r"\S")]
Origin = Annotated[
    str, Field(pattern=r"^http://(127\.0\.0\.1|localhost):[1-9][0-9]{0,4}$")
]


class Project(Settings):
    scope: Scope
    name: Text
    connector: Literal["synnnc_catalog"] | None = None
    models: Models
    currency: str = Field(min_length=1, max_length=4)
    min_similarity: float = Field(gt=0, le=1)
    aliases: dict[str, str]
    allowed_fields: list[Literal["price", "pack", "description"]] = Field(
        default_factory=lambda: ["price", "pack", "description"], min_length=1
    )

    origins: list[Origin] = Field(min_length=1, max_length=16)
    languages: list[Literal["en", "hi", "hinglish"]] = Field(min_length=1, max_length=3)
    theme: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    greeting: Text
    show_suggestions: bool
    suggestions: list[Text] = Field(max_length=6)

    @field_validator("origins")
    @classmethod
    def local_service(cls, origins):
        ports = {urlsplit(origin).port for origin in origins}
        if 8010 not in ports:
            raise ValueError("Include the local chatbot service origin")
        return origins


WINKIES = Scope(tenant_id="winkies", project_id="winkies")
DRAFT = Path(__file__).resolve().parents[1] / "projects" / "winkies.toml"


def validate_profile(data: dict, scope: Scope) -> Project:
    project = Project.model_validate(data)
    if project.scope != scope or not project.connector:
        raise ValueError("Project or source is not approved")
    require_public(
        project.name,
        project.greeting,
        *project.suggestions,
        *project.aliases.keys(),
        *project.aliases.values(),
    )
    return project


def runtime_model(project: Project) -> Project:
    if "CHAT_MODEL" not in os.environ:
        return project
    models = Models.model_validate(
        project.models.model_dump() | {"chat": os.environ["CHAT_MODEL"]}
    )
    return project.model_copy(update={"models": models})


def load_project() -> Project:
    """Read the operator draft. Never used for serving requests."""
    with DRAFT.open("rb") as stream:
        return validate_profile(tomllib.load(stream), WINKIES)
