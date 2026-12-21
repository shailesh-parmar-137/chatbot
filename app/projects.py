"""Trusted deployment configuration. A browser can only confirm the selected ID."""

import os
import tomllib
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.privacy import require_public

Identifier = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]


class Settings(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )


class Scope(Settings):
    tenant_id: Identifier
    project_id: Identifier


class Models(Settings):
    provider: Literal["ollama"]
    embedding: Literal["embeddinggemma"]
    chat: Literal["llama3.2", "llama3.2:latest", "qwen3:4b"]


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
