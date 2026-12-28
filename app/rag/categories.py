"""Product categories, counted and named from the saved product sections only."""

import re
from difflib import SequenceMatcher

from app.labels import source as source_label
from app.privacy import normalized
from app.projects import WINKIES
from app.rag.answers import refused, render
from app.rag.query import parse
from app.rag.retrieval import Matches

ASK = re.compile(
    r"\bcategor(?:y|ies)\b|\b(?:types?|kinds?|varieties|variety|range)\s+of\s+(?:cakes?|products?|snacks?)\b"
    r"|\b(?:cakes?|products?)\s+(?:types?|kinds?|varieties)\b|\bkitn[ie]\s+(?:types?|kinds?|prakar)\b"
    r"|श्रेणी|श्रेणियां|कैटेगरी|कैटेगरीज|प्रकार",
    re.I,
)
COUNT = re.compile(
    r"\bhow\s+many\b|\bcount\b|\bnumber\s+of\b|\bkitn[ie]\b|\btotal\b|कितनी|कितने", re.I
)
COPY = {
    "en": {
        "count": "Winkies has {n} product categories: {names}.",
        "list": "Winkies product categories: {names}.",
    },
    "hinglish": {
        "count": "Winkies mein {n} product categories hain: {names}.",
        "list": "Winkies ki product categories: {names}.",
    },
    "hi": {
        "count": "विंकीज़ में {n} प्रोडक्ट कैटेगरी हैं: {names}।",
        "list": "विंकीज़ की प्रोडक्ट कैटेगरी: {names}।",
    },
}
SUFFIX = " · Category"


def category_answer(question, index, project, language):
    text = normalized(question)
    if not ASK.search(text) or project.scope != WINKIES:
        return None
    if index.scope != WINKIES:
        return None
    query = parse(question, project, language)
    if {"price", "pack"} & set(query.fields) or query.size:
        return None
    sections = getattr(index, "sections", None)
    saved = sections() if callable(sections) else []
    found, ids = {}, []
    for n, section in enumerate(saved):
        slug = section.slug.removeprefix("products/")
        if (
            section.slug.startswith("products/")
            and section.title.endswith(SUFFIX)
            and slug in index.products
            and section.body.strip()
        ):
            found.setdefault(" ".join(section.body.split()), set()).add(slug)
            ids.append(n)
    if not found:
        return None
    # A named product asks about its own category, which the product path answers.
    named = {
        w
        for row in index.products.values()
        for w in re.findall(r"[a-z]+", row["name"].lower())
    } - {"winkies", "cake", "cakes", "roll", "swiss", "slice", "fruit", "veg", "mini"}
    if set(re.findall(r"[a-z]+", text.lower())) & named:
        return None
    language = query.language
    names = ", ".join(f"{name} ({len(slugs)})" for name, slugs in sorted(found.items()))
    kind = "count" if COUNT.search(text) else "list"
    body = COPY[language][kind].format(n=len(found), names=names)
    result = refused(language, index.snapshot)
    source = {"slug": "products", "name": "Product categories"}
    return result | {
        "page": "category",
        "status": "answered",
        "answer": body,
        "wording": "category_list",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "catalog"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["category"],
                "section_ids": ids,
                "selection": "product_categories",
            }
        ],
    }


LISTING = re.compile(
    r"\b(?:show|list|display|give|see|dikhao|dikhaiye|batao|bataiye|bare|baare|about|tell|details?|info|information|all|saare|sare|sabhi|which|what|konse|kaunse|"
    r"options?|available|have|hain|hai|me|mein|ke|ki|ka|the|your|our|do|you|products?|items?|"
    r"under|in|of|from|winkies|pack|packs|size|sizes|weight|weights|price|prices|rate|rates|gram|grams|gm|and|aur|sab|sabka|sabki|something|anything|kuch|more)\b|दिखाओ|सभी|सारे|के|में",
    re.I,
)


def close(typed, real):
    """Same word, or a typo of it ("cuckes" for "cupcake"): same first letter, long enough."""
    if typed == real:
        return True
    return (
        len(real) >= 4
        and len(typed) >= 3
        and typed[0] == real[0]
        and SequenceMatcher(None, typed, real).ratio() >= 0.75
    )


def stem(word):
    return word[:-1] if word.endswith("s") and len(word) > 3 else word


def category_listing(question, index, project, provider, language):
    """ "Show cupcakes" or "pound cakes dikhao": products saved under that category."""
    sections = getattr(index, "sections", None)
    if not callable(sections) or project.scope != WINKIES:
        return None
    if index.scope != WINKIES:
        return None
    saved = sections()
    groups = {}
    for section in saved:
        slug = section.slug.removeprefix("products/")
        if (
            section.slug.startswith("products/")
            and section.title.endswith(SUFFIX)
            and slug in index.products
        ):
            groups.setdefault(" ".join(section.body.split()), []).append(slug)
    text = normalized(question).casefold()
    rest = " ".join(LISTING.sub(" ", text).split())
    rest_words = [stem(w) for w in re.findall(r"[a-z]+", rest)]
    if not rest_words or len(rest_words) != len(rest.split()):
        return None
    for name, slugs in groups.items():
        wanted = [stem(w) for w in re.findall(r"[a-z]+", name.casefold())]
        # "enrobed cake" asks for the category "Enrobed": a spare "cake" is harmless.
        typed = rest_words
        if "cake" not in wanted and "cake" in typed and len(typed) > 1:
            typed = [w for w in typed if w != "cake"]
        if len(wanted) == len(typed) and all(
            close(a, b) for a, b in zip(typed, wanted)
        ):
            query = parse(question, project, language)
            docs = [index.products[s] for s in slugs]
            if "pack" not in project.allowed_fields:
                docs = [dict(d, pack="") for d in docs]
            fields = tuple(f for f in ("price", "pack") if f in project.allowed_fields)
            result = render(
                Matches(query.language, docs, fields, "browse"),
                provider,
                index,
                project,
            )
            # The website's own page for this category, shown as a link by the widget.
            result["page"] = "category/" + re.sub(
                r"[^a-z0-9]+", "-", name.lower()
            ).strip("-")
            return result
    return None


COUNT_Q = re.compile(
    r"\bhow\s+many\b|\bnumber\s+of\b|\btotal\b|\bcount\b|\bkitn[ie]\b|कितने|कितनी", re.I
)
COUNT_NOUN = re.compile(
    r"\b(?:products?|items?|cakes?|variants?|flavou?rs?|rolls?|varieties|variety)\b|प्रोडक्ट|केक",
    re.I,
)
COUNT_COPY = {
    "en": {
        "all": "Winkies has {n} products in the catalog.",
        "one": "Winkies has {n} products in {category}: {names}.",
    },
    "hinglish": {
        "all": "Winkies ke catalog mein {n} products hain.",
        "one": "Winkies ki {category} category mein {n} products hain: {names}.",
    },
    "hi": {
        "all": "विंकीज़ के कैटलॉग में {n} प्रोडक्ट हैं।",
        "one": "विंकीज़ की {category} कैटेगरी में {n} प्रोडक्ट हैं: {names}।",
    },
}


def product_count(question, index, project, language):
    """ "How many products" or "how many swiss rolls": counted from the saved product sections."""
    sections = getattr(index, "sections", None)
    if not callable(sections) or project.scope != WINKIES or index.scope != WINKIES:
        return None
    text = normalized(question)
    if not COUNT_Q.search(text):
        return None
    noun = bool(COUNT_NOUN.search(text))
    query = parse(question, project, language)
    if query.fields or query.size or re.search(r"\d", text):
        return None
    saved = sections()
    by_slug, ids = {}, {}
    for n, section in enumerate(saved):
        slug = section.slug.removeprefix("products/")
        if (
            section.slug.startswith("products/")
            and section.title.endswith(SUFFIX)
            and slug in index.products
        ):
            by_slug[slug] = " ".join(section.body.split())
            ids[slug] = n
    if not by_slug or set(by_slug) != set(index.products):
        return None
    stop = {
        "how",
        "many",
        "number",
        "total",
        "count",
        "kitn",
        "kitni",
        "kitne",
        "hain",
        "hai",
        "do",
        "you",
        "have",
        "are",
        "there",
        "variant",
        "flavour",
        "flavor",
        "varieties",
        "variety",
    }
    base = [
        w
        for w in (
            stem(w) for w in re.findall(r"[a-z]+", LISTING.sub(" ", text.casefold()))
        )
        if w not in stop
    ]
    category = None
    # "slice cakes" and "swiss rolls" keep their noun; a bare "cakes" or "rolls" is just the noun.
    for words in (base, [w for w in base if w not in {"cake", "roll"}]):
        for name in sorted(set(by_slug.values())):
            wanted = [stem(w) for w in re.findall(r"[a-z]+", name.casefold())]
            if (
                words
                and len(wanted) == len(words)
                and all(close(a, b) for a, b in zip(words, wanted))
            ):
                category = name
                break
        if category:
            break
    if category is None and [w for w in base if w not in {"cake", "roll"}]:
        return None
    if category is None and not noun:
        return None
    lang = query.language
    if category:
        slugs = sorted(s for s, c in by_slug.items() if c == category)
        names = ", ".join(index.products[s]["name"] for s in slugs)
        body = COUNT_COPY[lang]["one"].format(
            n=len(slugs), category=category, names=names
        )
        selection = "category_count"
    else:
        slugs = sorted(by_slug)
        body = COUNT_COPY[lang]["all"].format(n=len(slugs))
        selection = "product_count"
    result = refused(lang, index.snapshot)
    source = {"slug": "products", "name": "Product categories"}
    return result | {
        "status": "answered",
        "answer": body,
        "wording": "product_count",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "catalog"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["category"],
                "section_ids": [ids[s] for s in slugs],
                "selection": selection,
            }
        ],
        "page": "category"
        if not category
        else "category/" + re.sub(r"[^a-z0-9]+", "-", category.lower()).strip("-"),
    }
