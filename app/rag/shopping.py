"""Translate a local intent into bounded, read-only queries over the active index."""

import re
from decimal import Decimal

from app.conversation import Budget
from app.rag.answers import refused, render
from app.rag.query import DIGITS, FILLER, REFERENCE, pack_key, parse, tokens
from app.rag.retrieval import Matches, retrieve

# These are grammatical words, never candidate names, prices or responses.
MODIFIERS = set(
    """ek per each single one net total pouch piece bhai hota hoti hotey hote aata aati
uska uski uske inse inme inmein inka inki unme inn unmein iska iski ye yeh woh wo these those it its that this
konsa kaunsa sabse sasta sasti cheapest least lowest expensive cheap kam
ab now instead alawa alava badle aur kuch other else another what about me
under below within less than upto up to maximum max budget tak andar mere paas pas mujhe
sirf rs inr rupees rupee rupay milega milenga milenge sakta hu get can have only options
कौन सा सबसे सस्ता सस्ती इनमें उसका उसकी एक होता मिलेगा तक अब दिखाओ रुपये में कम अंदर पास मेरे इसकी""".split()
)
MONEY = re.compile(r"(?<![\w.,+\-])([0-9]{1,7}(?:[.][0-9]{1,2})?)(?![\w.,])")
STRICT = re.compile(r"\b(?:under|below|less than|se kam)\b|से कम", re.I)


CAP = re.compile(
    r"₹|\b(?:under|below|less than|within|up to|upto|budget|max|maximum|tak|andar|se kam|rupees?|rupay[e]?|rs|inr)\b|रुपये|बजट|तक|से कम",
    re.I,
)


# An unambiguous superlative needs no classifier. compare() still checks every price.
CHEAPEST = re.compile(
    r"\b(?:sabse\s+(?:sasta|sasti|cheap|kam\s+(?:price|daam|dam|rate|kimat|keemat))"
    r"|cheapest|least\s+expensive|lowest\s+(?:price|priced|cost))\b"
    r"|सबसे\s+(?:सस्ता|सस्ती)|सबसे\s+कम\s+(?:कीमत|दाम)"
)


def categories(index, project):
    """Public category words per product, from the saved product sections."""
    sections = getattr(index, "sections", None)
    found = {}
    for section in sections() if callable(sections) else ():
        slug = section.slug.removeprefix("products/")
        if (
            section.slug.startswith("products/")
            and section.title.endswith(" · Category")
            and slug in index.products
        ):
            found.setdefault(slug, set()).update(
                tokens(section.body, project.aliases) - FILLER
            )
    return found


def candidates(index, project, terms):
    """Name or category intersection on the whole scoped catalog. Unknown modifiers fail closed."""
    brand = tokens(project.name, project.aliases)
    category = categories(index, project)
    names = {
        slug: (tokens(p["name"], project.aliases) - brand - FILLER)
        | category.get(slug, set())
        for slug, p in index.products.items()
    }
    vocabulary = set().union(*names.values())
    requested = terms & vocabulary
    if terms - requested - MODIFIERS:
        return None, None
    return requested, [key for key, name in names.items() if requested <= name]


def compare(
    index, project, provider, language, slugs, budget, minimum=False, selected=None
):
    if "price" not in project.allowed_fields or index.scope != project.scope:
        return refused(language, index.snapshot)
    rows = [index.products[s] for s in slugs if s in index.products]
    if len(rows) != len(slugs) or not rows or any(not p["price"] for p in rows):
        return refused(language, index.snapshot)
    grouped = {}
    for p in rows:
        key = (
            frozenset(
                tokens(p["name"], project.aliases)
                - tokens(project.name, project.aliases)
                - FILLER
            ),
            pack_key(p["pack"]),
        )
        if key in grouped and Decimal(grouped[key]["price"]) != Decimal(p["price"]):
            return render(
                Matches(language, [], ("price",), "conflict"), provider, index, project
            )
        grouped.setdefault(key, p)
    rows = list(grouped.values())
    if budget:
        rows = [p for p in rows if budget.allows(Decimal(p["price"]))]
    rows.sort(key=lambda p: (Decimal(p["price"]), p["slug"]))
    if minimum and rows:
        rows = [p for p in rows if Decimal(p["price"]) == Decimal(rows[0]["price"])]
    if selected:
        rows = [p for p in rows if p["slug"] == selected]
    if not rows:
        return refused(language, index.snapshot)
    if "pack" not in project.allowed_fields:
        rows = [dict(p, pack="") for p in rows]
    matches = Matches(
        language, rows, ("price",), "terms" if len(rows) == 1 else "browse"
    )
    result = render(matches, provider, index, project)
    if result["status"] == "answered":
        result["_budget"] = budget
    return result


def interpret(question, index, project, provider, language, model, previous, selected):
    """Called after privacy and access checks. Keep all source verification downstream."""
    query = parse(question, project, language)
    if (
        index.scope != project.scope
        or query.size
        or len(query.fields) > 1
        or "description" in query.fields
    ):
        return None
    raw = question.lower().translate(DIGITS)
    if any(c in raw for c in "$€£%<>+-−") or re.search(
        r"\d\s*[,/]\s*\d|\b(?:more than|at least|over|above)\b", raw
    ):
        return None
    amounts = MONEY.findall(raw)
    if len(amounts) > 1:
        return None
    terms = parse(MONEY.sub(" ", raw), project, language).terms
    requested, slugs = candidates(index, project, terms)
    if previous and (
        previous.scope != project.scope or previous.snapshot_id != index.snapshot_id
    ):
        return None
    if selected and (not previous or selected not in previous.slugs):
        return None
    if model.embedding != provider.identity:
        return None
    # A direct field request on an established product does not need the
    # classifier to rediscover the same field from an informal word order.
    if previous and query.fields and not amounts and terms <= REFERENCE:
        intent = query.fields[0]
        requested, slugs = set(), previous.slugs
    elif CHEAPEST.search(raw) and not amounts:
        intent = "cheapest"
    else:
        intent, confidence = model.classify(provider.embed([question])[0])
        if confidence < (0.70 if intent == "identity" else 0.5):
            return None
    lang = query.language
    if (
        intent == "identity"
        and not query.fields
        and not selected
        and not requested
        and not amounts
    ):
        # Identity has no catalog claims. Only the approved profile may supply the name.
        if not tokens(question, project.aliases).intersection(
            set().union(
                *(tokens(p["name"], project.aliases) for p in index.products.values())
            )
            - tokens(project.name, project.aliases)
        ):
            return "identity"
    if requested is None or not slugs:
        return None
    # With no product named, the superlative covers the whole saved catalog.
    whole_catalog = intent == "cheapest" and not requested and not previous
    budget = previous.budget if previous else None
    if amounts:
        if (
            not CAP.search(raw)
            or intent != "budget"
            or "pack" in query.fields
            or project.currency != "₹"
        ):
            return None
        budget = Budget(Decimal(amounts[0]), bool(STRICT.search(raw)))
        return compare(index, project, provider, lang, slugs, budget, selected=selected)
    if (
        intent == "cheapest"
        and "pack" not in query.fields
        and (previous or requested or whole_catalog)
    ):
        if previous:
            slugs = [s for s in previous.slugs if s in slugs]
        return compare(index, project, provider, lang, slugs, budget, True, selected)
    if intent == "browse" and requested and budget and not query.fields:
        return compare(index, project, provider, lang, slugs, budget, selected=selected)
    if terms & {
        "under",
        "below",
        "within",
        "budget",
        "least",
        "cheapest",
        "lowest",
        "sabse",
        "sasta",
        "sasti",
        "सबसे",
        "सस्ता",
    }:
        return None
    if intent not in {"price", "pack"} or (query.fields and intent not in query.fields):
        return None
    if not requested:
        if not previous:
            return None
        scoped = previous.slugs if not selected else (selected,)
        if (
            any(s not in index.products for s in scoped)
            or intent not in project.allowed_fields
        ):
            return None
        docs = [index.products[s] for s in scoped]
        if "pack" not in project.allowed_fields:
            docs = [dict(p, pack="") for p in docs]
        matches = Matches(
            lang, docs, (intent,), "terms" if len(docs) == 1 else "ambiguous"
        )
    else:
        # Re-enter the ordinary identity, exact-variant and vector checks.
        canonical = " ".join(sorted(requested)) + " " + intent
        matches = retrieve(canonical, index, provider, project, lang, selected)
        budget = None
    result = render(matches, provider, index, project)
    result["_budget"] = budget
    return result
