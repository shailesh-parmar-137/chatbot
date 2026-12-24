"""Filter the active catalog by identity before accepting vector evidence."""

from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

from app.privacy import unsafe_request
from app.projects import Project, Scope
from app.provider import Embedder
from app.providers import ModelUnavailable
from app.rag.query import FILLER, correct, pack_key, parse, tokens


class CatalogIndex(Protocol):
    scope: Scope
    snapshot_id: UUID
    synced_at: str
    products: dict[str, dict[str, str]]

    def rank(self, vector: list[float]) -> list[tuple[dict[str, str], float]]: ...


# The quality check turns this off so a search outage is reported, not hidden.
DEGRADE = True


@dataclass(frozen=True)
class Matches:
    language: str
    docs: list[dict[str, str]]
    fields: tuple[str, ...]
    reason: Literal[
        "absent", "exact", "terms", "browse", "ambiguous", "conflict", "selected"
    ]
    pack_matched: bool = False


def retrieve(
    question: str,
    index: CatalogIndex,
    embedder: Embedder,
    project: Project,
    language: str,
    selected_slug: str | None = None,
) -> Matches:
    query = parse(question, project, language)
    empty = Matches(query.language, [], query.fields, "absent")
    if not query.valid or index.scope != project.scope or unsafe_request(question):
        return empty
    fields = query.fields or ("description",)
    if query.size and "pack" not in project.allowed_fields:
        return empty
    if query.fields and not set(query.fields).intersection(project.allowed_fields):
        return empty

    filler = FILLER | tokens(project.name, project.aliases)
    names = {
        slug: tokens(p["name"], project.aliases) - filler
        for slug, p in index.products.items()
    }
    vocabulary = set().union(*names.values())
    terms = {correct(term, vocabulary) for term in query.terms}
    possible = {slug for slug, name in names.items() if terms <= name}
    exact = {slug for slug in possible if names[slug] == terms}
    # The family itself can have a record alongside its named variants.
    if terms and exact and not query.browse:
        possible = exact
    if query.size:
        possible = {
            slug
            for slug in possible
            if pack_key(index.products[slug]["pack"]) == query.size
        }
    if not possible or (selected_slug is not None and selected_slug not in possible):
        return empty

    try:
        vector = embedder.embed(
            [" ".join(sorted(terms)) or f"{project.name} products"]
        )[0]
    except ModelUnavailable:
        if not DEGRADE:
            raise
        # Search is down or rate limited. Words already named the product (every term is
        # inside its name), so answer from them. Without any term there is nothing to go on.
        if not terms:
            raise
        eligible = [p for p in index.products.values() if p["slug"] in possible]
    else:
        eligible = [
            p
            for p, score in index.rank(vector)
            if p["slug"] in possible and score >= project.min_similarity
        ]
    if not eligible:
        return empty
    # A weak runner-up must never turn an ambiguous fact into a single answer.
    if (
        not query.browse
        and len(eligible) != len(possible)
        and (query.fields or len(eligible) == 1)
    ):
        return empty

    # Group identical variants before honoring a choice. A slug cannot resolve
    # inconsistent facts about the same product and pack.
    groups = {}
    for p in eligible:
        key = (frozenset(names[p["slug"]]), pack_key(p["pack"]))
        groups.setdefault(key, []).append(p)
    docs = []
    for group in groups.values():
        for field in fields:
            if len(group) == 1 or field not in project.allowed_fields:
                continue
            values = {index.products[p["slug"]][field] for p in group}
            if "" in values and len(values) > 1:
                return empty
            if field == "pack":
                values = {pack_key(value) for value in values}
            if len(values) > 1:
                return Matches(query.language, [], query.fields, "conflict")
        docs.append(group[0])

    if selected_slug is not None:
        if len(docs) < 2:
            return empty
        docs = [p for p in docs if p["slug"] == selected_slug]
        if not docs:
            return empty
        reason = "selected"
    elif query.browse or (len(docs) > 1 and not query.fields):
        reason = "browse"
    elif len(docs) > 1:
        reason = "ambiguous"
    else:
        reason = "exact" if exact else "terms"
    if "pack" not in project.allowed_fields:
        docs = [dict(doc, pack="") for doc in docs]
        if len({doc["name"] for doc in docs}) != len(docs):
            return empty
    return Matches(
        query.language, docs, query.fields, reason, pack_matched=bool(query.size)
    )
