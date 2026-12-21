"""Offsets are zero-based Unicode character ranges in the normalized description."""

import re
from dataclasses import dataclass

MAX_CHARS = 800
MAX_SENTENCES = 8
BOUNDARY = re.compile(r"(?<=[.!?।])\s+")


@dataclass(frozen=True)
class Passage:
    slug: str
    ordinal: int
    start: int
    end: int

    def document(self, product):
        if product["slug"] != self.slug:
            raise ValueError("Wrong passage source")
        text = product["description"][self.start : self.end]
        return f"{product['name']} {product['pack']} {text}".strip()


def split(product, *, legacy=False):
    """Prefer whole sentences. Keep every character, even in unpunctuated text."""
    text = product["description"]
    start = ordinal = 0
    while not legacy and start < len(text):
        limit = min(start + MAX_CHARS, len(text))
        end = None
        for number, match in enumerate(BOUNDARY.finditer(text, start, limit), 1):
            end = match.end()
            if number == MAX_SENTENCES:
                break
        else:
            if limit == len(text):
                break
        if end is None:
            space = text.rfind(" ", start, limit)
            end = space + 1 if space > start else limit
        yield Passage(product["slug"], ordinal, start, end)
        ordinal += 1
        start = end
    # A product without description is searchable by name and pack.
    if start < len(text) or ordinal == 0:
        yield Passage(product["slug"], ordinal, start, len(text))


def excerpt(text, start, end):
    # Never quote a sentence fragment as a standalone claim after a hard split.
    if not 0 <= start <= end <= len(text):
        raise ValueError("Invalid passage range")
    if not text:
        return ""
    left = 0
    for match in BOUNDARY.finditer(text):
        if match.end() <= start:
            left = match.end()
        if match.end() >= end:
            return text[left : match.end()].strip()
    return text[left:].strip()
