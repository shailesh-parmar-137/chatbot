"""Ephemeral references for the current widget only. No transcripts or product facts."""

import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from app.labels import source as source_label
from app.projects import Scope


@dataclass(frozen=True)
class Budget:
    maximum: Decimal
    strict: bool

    def allows(self, price):
        return price < self.maximum if self.strict else price <= self.maximum


@dataclass(frozen=True)
class Context:
    scope: Scope
    revision: int
    snapshot_id: UUID
    slugs: tuple[str, ...]
    budget: Budget | None
    expires: float


class Conversations:
    """Accessed under the same single-process lock as chat requests."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.entries = OrderedDict()

    def get(self, key, profile):
        now = self.clock()
        while self.entries and next(iter(self.entries.values())).expires <= now:
            self.entries.popitem(last=False)
        previous = self.entries.get(key)
        if (
            previous
            and previous.scope == profile.project.scope
            and previous.revision == profile.revision
        ):
            return previous
        return None

    def remember(self, profile, result):
        budget = result.pop("_budget", None)
        if result.get("status") not in {"answered", "clarify"} or not result.get(
            "citations"
        ):
            return
        label = (
            "nutrition label"
            if result.get("wording") == "nutrition_label"
            else "catalog"
        )
        if not all(
            c["source"] == source_label(profile.project.name, label)
            for c in result["citations"]
        ):
            return
        slugs = tuple(s["slug"] for s in result["sources"])
        if not 1 <= len(slugs) <= 100:
            return
        key = secrets.token_urlsafe(24)
        self.entries[key] = Context(
            profile.project.scope,
            profile.revision,
            UUID(result["snapshot_id"]),
            slugs,
            budget,
            self.clock() + 600,
        )
        result["context"] = key
        if len(self.entries) > 256:
            self.entries.popitem(last=False)
