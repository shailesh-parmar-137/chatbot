"""Match approved product terms before asking the local index for neighbors."""

import re
from dataclasses import dataclass
from typing import Protocol

from app.projects import Project
from app.provider import Embedder


class CatalogIndex(Protocol):
    synced_at: str
    products: dict[str, dict[str, str]]

    def rank(self, vector: list[float]) -> list[tuple[dict[str, str], float]]: ...


@dataclass(frozen=True)
class Matches:
    language: str
    docs: list[dict[str, str]]
    field: str | None = None
    browse: bool = False


FILLER = set(
    """a the is are there about which tell me show i want list all please do you have
of how what s for in give your products product options catalogue catalog flavours flavors available
ka ke ki ko starting hai hain h kya kitne kitna kitni batao bataiye btao dikhao kaun konse kaunse se sa wale wala
wali mujhe mein mai aur milta milti milega chahiye baare bare
की का के है हैं क्या कितना कितनी कितने बताओ बताइए बारे में मुझे कौन से सभी दिखाओ""".split()
)
FIELDS = {
    "price": set(
        "price prices cost rate much daam dam kimat keemat rupaye कीमत दाम रेट प्राइस".split()
    ),
    "pack": set("pack weight size wajan vajan grams वजन पैक".split()),
    "description": set(
        "info information detail details description describe jankari जानकारी विवरण".split()
    ),
}


def tokens(text, aliases):
    words = re.findall(r"[a-z0-9]+|[\u0900-\u097f]+", text.lower())
    return {aliases.get(w, w) for w in words}


def retrieve(
    question: str,
    index: CatalogIndex,
    embedder: Embedder,
    project: Project,
    language: str,
) -> Matches:
    words = tokens(question, project.aliases)
    if language == "auto":
        language = (
            "hi"
            if re.search(r"[\u0900-\u097f]", question)
            else (
                "hinglish"
                if words.intersection(
                    "ka ki ke hai hain batao kya kitna dikhao mujhe".split()
                )
                else "en"
            )
        )

    if language not in project.languages:
        language = project.languages[0]

    empty = Matches(language, [])
    fields = [key for key, vocab in FIELDS.items() if words & vocab]
    filler = FILLER | tokens(project.name, project.aliases)
    query = words.difference(filler, *FIELDS.values())
    if len(fields) > 1 or not words:
        return empty
    browse = (
        not query
        and not fields
        and bool(words & {"products", "catalog", "catalogue", "flavours", "flavors"})
    )
    if not query and not browse:
        return empty
    names = {
        slug: tokens(p["name"], project.aliases) - filler
        for slug, p in index.products.items()
    }
    possible = {slug for slug, name in names.items() if query <= name}
    if not possible:
        return empty
    exact = {slug for slug in possible if names[slug] == query}
    if query and exact:
        possible = exact
    vector = embedder.embed([" ".join(sorted(query)) or f"{project.name} products"])[0]
    eligible = [
        p
        for p, score in index.rank(vector)
        if p["slug"] in possible and score >= project.min_similarity
    ]
    if not eligible:
        return empty
    # A weak runner-up must not silently resolve an ambiguous price to one product.
    if len(possible) > 1 and len(eligible) == 1 and not browse:
        return empty
    return Matches(language, eligible, fields[0] if fields else None, browse)
