"""Trusted deployment configuration. A browser can only confirm the selected ID."""

import os
import tomllib
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Identifier = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Scope(Settings):
    tenant_id: Identifier
    project_id: Identifier


class Models(Settings):
    provider: Literal["ollama"]
    embedding: Literal["embeddinggemma"]
    chat: Literal["llama3.2", "llama3.2:latest", "qwen3:4b"]


class Project(Settings):
    scope: Scope
    name: str = Field(min_length=1)
    connector: Literal["synnnc_catalog"] | None = None
    models: Models
    currency: str = Field(min_length=1, max_length=4)
    min_similarity: float = Field(gt=0, le=1)
    aliases: dict[str, str]


WINKIES = Scope(tenant_id="winkies", project_id="winkies")


def load_project() -> Project:
    path = Path(__file__).resolve().parents[1] / "projects" / "winkies.toml"
    with path.open("rb") as stream:
        settings = tomllib.load(stream)
    if "CHAT_MODEL" in os.environ:
        settings["models"]["chat"] = os.environ["CHAT_MODEL"]
    project = Project.model_validate(settings)
    if project.scope != WINKIES:
        raise ValueError("Unapproved pilot scope")
    return project


PILOT = load_project()
