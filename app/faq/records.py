"""Trusted settings and published records for the optional local FAQ module."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, NaiveDatetime, model_validator

from app.privacy import require_public
from app.projects import Identifier, Scope, Settings, Text


class VersionPriority(Settings):
    topic: Identifier
    version: Text
    priority: int


class Source(Settings):
    name: Text
    priority: int = 0
    overrides: tuple[VersionPriority, ...] = ()

    @model_validator(mode="after")
    def check_source(self):
        require_public(self.name)
        keys = {(rule.topic, rule.version) for rule in self.overrides}
        if len(keys) != len(self.overrides):
            raise ValueError("Duplicate FAQ priority")
        return self

    def priority_for(self, topic, version):
        for rule in self.overrides:
            if rule.topic == topic and rule.version == version:
                return rule.priority
        return self.priority


class Access(Settings):
    scope: Scope
    region: Identifier
    timezone: Text
    sources: tuple[Source, ...] = ()
    enabled: bool = False
    min_similarity: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def check_access(self):
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError:
            raise ValueError("Unknown FAQ timezone") from None
        if self.enabled and not self.sources:
            raise ValueError("No approved FAQ source")
        if len({s.name for s in self.sources}) != len(self.sources):
            raise ValueError("Duplicate FAQ source")
        return self


class Version(Settings):
    scope: Scope
    region: Identifier
    topic: Identifier
    source: Text
    section: Text
    version: Text
    title: Text
    aliases: tuple[Text, ...] = ()
    wording: Annotated[str, Field(min_length=1, max_length=4000, pattern=r"\S")]
    status: Literal["draft", "published"] = "draft"
    approved: bool = False
    starts_at: NaiveDatetime
    expires_at: NaiveDatetime | None = None

    @model_validator(mode="after")
    def public_record(self):
        require_public(
            self.source,
            self.section,
            self.version,
            self.title,
            *self.aliases,
            self.wording,
        )
        if self.expires_at is not None and self.expires_at <= self.starts_at:
            raise ValueError("Invalid FAQ validity interval")
        return self


def instant(local: datetime, zone: ZoneInfo) -> datetime:
    """Reject ambiguous or skipped wall times instead of guessing a DST offset."""
    first = local.replace(tzinfo=zone, fold=0)
    if first.utcoffset() != first.replace(fold=1).utcoffset():
        raise ValueError("Ambiguous or nonexistent FAQ time")
    return first.astimezone(UTC)
