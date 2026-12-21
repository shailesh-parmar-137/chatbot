"""Optional, in-memory policy retrieval. No business connector or action tools."""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from app.faq.records import Access, Version, instant
from app.privacy import normalized, unsafe_request, unsafe_text
from app.provider import Embedder
from app.providers import ModelUnavailable, ReindexRequired

MESSAGES = {
    "en": (
        "I couldn't verify a current policy.",
        "The approved sources disagree. I can't confirm one rule.",
        "I can explain published policies. I can't process requests or check accounts.",
    ),
    "hi": (
        "मौजूदा नीति की पुष्टि नहीं हुई।",
        "स्वीकृत स्रोत अलग-अलग नियम बताते हैं। एक नियम की पुष्टि नहीं हुई।",
        "मैं प्रकाशित नीतियाँ बता सकता हूँ। अनुरोध पर कार्रवाई या खाते की जाँच नहीं कर सकता।",
    ),
    "hinglish": (
        "Current policy verify nahi hui.",
        "Approved sources mein alag rules hain. Ek rule confirm nahi hua.",
        "Main published policies bata sakta hoon. Request process ya account check nahi kar sakta.",
    ),
}

# Only an informational phrase can bypass the catalog's blanket refund block.
REFUND_INFO = re.compile(r"refund (?:policy|rules)(?: kya hai)?|रिफंड पॉलिसी(?: क्या है)?")
INTRO = re.compile(
    r"^(?:please )?(?:what (?:is|are) |(?:can you )?tell me about )?(?:the )?"
)


def phrase(text: str) -> str:
    key = normalized(text).casefold().rstrip(" ?!।.")
    return INTRO.sub("", key, count=1)


def allowed_question(question: str) -> bool:
    if not 0 < len(question) <= 400 or unsafe_text(question):
        return False
    return not unsafe_request(question) or bool(REFUND_INFO.fullmatch(phrase(question)))


def utc(stamp: datetime) -> datetime:
    if stamp.utcoffset() is None:
        raise ValueError("An absolute FAQ timestamp is required")
    return stamp.astimezone(UTC)


def unit(vector):
    length = math.hypot(*vector)
    if not 0 < length < math.inf:
        raise ModelUnavailable
    return tuple(value / length for value in vector)


@dataclass(frozen=True)
class Entry:
    record: Version
    priority: int
    start: datetime
    end: datetime | None
    vector: tuple[float, ...]

    def current(self, at):
        return self.start <= at and (self.end is None or at < self.end)


@dataclass(frozen=True)
class FaqIndex:
    access: Access
    snapshot_id: UUID
    synced_at: datetime
    model: str | None
    entries: tuple[Entry, ...]

    @classmethod
    def build(
        cls,
        access: Access,
        records: Iterable[Version],
        embedder: Embedder,
        *,
        synced_at: datetime,
    ):
        stamp = utc(synced_at)
        zone = ZoneInfo(access.timezone)
        sources = {s.name: s for s in access.sources}
        rows = []
        seen = set()
        if access.enabled:
            for row in records:
                if (
                    row.scope != access.scope
                    or row.region != access.region
                    or row.source not in sources
                    or row.status != "published"
                    or not row.approved
                ):
                    continue
                start = instant(row.starts_at, zone)
                end = instant(row.expires_at, zone) if row.expires_at else None
                if end is not None and end <= stamp:
                    continue
                key = (row.topic, row.source, row.version)
                if key in seen:
                    raise ValueError("Duplicate FAQ version")
                seen.add(key)
                rows.append((row, start, end))

        identity = embedder.identity if rows else None
        entries = []
        for offset in range(0, len(rows), 32):
            batch = rows[offset : offset + 32]
            vectors = embedder.embed([row.title for row, _, _ in batch])
            if len(vectors) != len(batch) or embedder.identity != identity:
                raise ModelUnavailable
            for (row, start, end), vector in zip(batch, vectors, strict=True):
                if entries and len(vector) != len(entries[0].vector):
                    raise ModelUnavailable
                priority = sources[row.source].priority_for(row.topic, row.version)
                entries.append(Entry(row, priority, start, end, unit(vector)))
        return cls(access, uuid4(), stamp, identity, tuple(entries))

    def reference(self, entry: Entry):
        row = entry.record
        zone = ZoneInfo(self.access.timezone)
        return {
            "project_id": self.access.scope.project_id,
            "region": self.access.region,
            "source": row.source,
            "title": row.title,
            "section": row.section,
            "version": row.version,
            "timezone": self.access.timezone,
            "starts_at": entry.start.astimezone(zone).isoformat(),
            "expires_at": entry.end.astimezone(zone).isoformat() if entry.end else None,
            "snapshot_id": str(self.snapshot_id),
            "synced_at": self.synced_at.isoformat(),
        }

    def answer(
        self,
        question: str,
        access: Access,
        embedder: Embedder,
        *,
        language="en",
        at: datetime | None = None,
    ):
        """Access and the optional test clock belong to the trusted caller."""
        missing, conflict, read_only = MESSAGES[language]
        unavailable = {"status": "unavailable", "answer": missing, "citations": []}
        if not access.enabled or access != self.access:
            return unavailable
        if not allowed_question(question):
            return unavailable | {"answer": read_only}
        now = utc(at) if at is not None else datetime.now(UTC)
        if now < self.synced_at:
            return unavailable

        current = [e for e in self.entries if e.current(now)]
        key = phrase(question)
        matches = [
            e
            for e in current
            if key
            and any(key == phrase(p) for p in (e.record.title, *e.record.aliases))
        ]
        topics = {e.record.topic for e in matches}
        if len(topics) != 1:
            return unavailable
        if embedder.identity != self.model:
            raise ReindexRequired
        # Only a normalized, approved phrase reaches the local search model.
        vectors = embedder.embed([key])
        if (
            len(vectors) != 1
            or len(vectors[0]) != len(matches[0].vector)
            or embedder.identity != self.model
        ):
            raise ModelUnavailable
        query = unit(vectors[0])
        # Never let a better score break a tie between rules.
        if max(math.sumprod(query, e.vector) for e in matches) < access.min_similarity:
            return unavailable

        candidates = [e for e in current if e.record.topic in topics]
        highest = max(e.priority for e in candidates)
        winners = [e for e in candidates if e.priority == highest]
        # Recheck both expiry and a possible new effective version after inference.
        checked = now if at is not None else datetime.now(UTC)
        if current != [e for e in self.entries if e.current(checked)]:
            return unavailable
        disputed = len({e.record.wording for e in winners}) > 1
        return {
            "status": "conflict" if disputed else "answered",
            "answer": conflict if disputed else winners[0].record.wording,
            "citations": [self.reference(e) for e in winners],
        }
