"""Side-by-side price and pack for two or more named products. Facts come from the index only."""

import re

from app.projects import WINKIES
from app.rag.answers import render
from app.rag.query import parse
from app.rag.retrieval import Matches, retrieve

TRIGGER = re.compile(
    r"\b(?:compare|comparison|compared|versus|vs\.?|difference|differences|differ|fark|antar|farak)\b"
    r"|तुलना|अंतर|फ़र्क|फर्क",
    re.I,
)
SEPARATOR = re.compile(
    r"\s+(?:vs\.?|versus|aur|and|or|ya|with|se|ke\s+beech|और|या)\s+|\s*(?:,|/|&)\s*",
    re.I,
)
NOISE = re.compile(
    r"\b(?:compare|comparison|difference|differences|between|fark|farak|antar|kya|hai|hain|me|mein|mai|"
    r"the|of|price|prices|pack|size|weight|rate|kitna|kitne|batao|bataye|dono|both|two|"
    r"which|better|cheaper|tell)\b|तुलना|अंतर|क्या|है|में|दोनों",
    re.I,
)


def compare_answer(question, index, project, provider, language):
    """Returns a result, or None when the question is not a clear two-product comparison."""
    if not TRIGGER.search(question) or project.scope != WINKIES:
        return None
    if index.scope != WINKIES:
        return None
    whole = parse(question, project, language)
    fields = tuple(f for f in whole.fields if f in ("price", "pack")) or (
        "price",
        "pack",
    )
    if "price" not in project.allowed_fields:
        fields = tuple(f for f in fields if f != "price")
    if not fields:
        return None
    parts = [
        text
        for text in (NOISE.sub(" ", p).strip() for p in SEPARATOR.split(question))
        if text and parse(text, project, language).terms
    ]
    if len(parts) < 2 or len(parts) > 4:
        return None
    docs = []
    for part in parts:
        # A price field makes "veg" in a product name a name, not a diet claim.
        found = retrieve(part + " price", index, provider, project, language)
        if not found.docs:
            return None
        if len(found.docs) > 1:
            # One side names a whole family. Ask which member, never guess.
            return render(
                Matches(found.language, found.docs, fields, "ambiguous"),
                provider,
                index,
                project,
            )
        if found.docs[0]["slug"] not in {d["slug"] for d in docs}:
            docs.append(found.docs[0])
    if len(docs) < 2:
        return None
    if "pack" not in project.allowed_fields:
        docs = [dict(d, pack="") for d in docs]
    return render(
        Matches(whole.language, docs, fields, "browse"), provider, index, project
    )
