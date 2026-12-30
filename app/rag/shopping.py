"""Translate a local intent into bounded, read-only queries over the active index."""

import re
from decimal import Decimal

from app.conversation import Budget
from app.rag.answers import LIST_LIMIT, limit_list, refused, render
from app.rag.query import DIGITS, FILLER, REFERENCE, correct, pack_key, parse, tokens
from app.rag.retrieval import Matches, retrieve

# These are grammatical words, never candidate names, prices or responses.
MODIFIERS = set(
    """ek per each single one net total pouch piece bhai hota hoti hotey hote aata aati
uska uski uske inse inme inmein inka inki unme inn unmein iska iski ye yeh woh wo these those it its that this
konsa kaunsa konsi konse kaunsi kaunse kon si sa sabse sasta sasti cheapest least lowest expensive cheap chep cheep kam mahenga
between beech range with their saath list most priciest costliest costly highest mehenga mehnga mahanga mehengi महंगा महंगी सबसे
ab now instead alawa alava badle aur kuch other else another what about me
anything everything something belows stuff
under below within less than upto up to maximum max budget tak andar mere paas pas mujhe
above over more greater at minimum min zyada jyada upar
sirf rs inr rupees rupee rupay milega milenga milenge sakta hu get can have only options
प्रोडक्ट प्रोडक्ट्स बीच साथ सहित कौन सा सबसे सस्ता सस्ती इनमें उसका उसकी एक होता मिलेगा तक अब दिखाओ रुपये में कम अंदर पास मेरे इसकी""".split()
)
MONEY = re.compile(r"(?<![\w.,+\-])([0-9]{1,7}(?:[.][0-9]{1,2})?)(?![\w.,])")
SE_KAM = re.compile(r"\bse\s+(?:kam|sast[ai])\b|से कम")
# "above 50", "at least 50", "50 se zyada": a lower limit on the price.
FLOOR = re.compile(
    r"\b(?:above|over|more than|greater than|at least|minimum|se\s+(?:zyada|jyada|upar|mehn?ga|mahanga))\b"
    r"|से ज़्यादा|से ज्यादा|से ऊपर",
    re.I,
)
FLOOR_OPEN = re.compile(r"\b(?:at least|minimum)\b", re.I)
STRICT = re.compile(r"\b(?:under|below|less than|se kam|se sast[ai])\b|से कम", re.I)


CAP = re.compile(
    r"₹|\b(?:under|below|less than|within|up to|upto|budget|max|maximum|tak|andar|se kam|se sast[ai]|rupees?|rupay[e]?|rs|inr)\b|रुपये|बजट|तक|से कम",
    re.I,
)


# An unambiguous superlative needs no classifier. compare() still checks every price.
# Words that decide a price question. A plain typo in one of them ("sabase", "prodyct") must
# not turn a clear question into "not found". Only adjacent swaps and single-letter slips.
SHOP_VOCAB = {
    "sabse", "sasta", "sasti", "cheapest", "product", "products", "priciest", "mehnga",
    "mehenga", "mahanga", "costly", "expensive", "lowest", "least", "price", "prices",
}  # fmt: skip

CHEAPEST = re.compile(
    r"\b(?:sabse\s+(?:sasta|sasti|cheap|kam\s+(?:price|daam|dam|rate|kimat|keemat))"
    r"|sast[ai]|cheap(?:est)?|ch[e]{1,2}p|inexpensive|least\s+expensive|lowest\s+(?:price|priced|cost))\b"
    r"|सबसे\s+(?:सस्ता|सस्ती)|सबसे\s+कम\s+(?:कीमत|दाम)"
)

PRICIEST = re.compile(
    r"\b(?:sabse\s+(?:mehenga|mehnga|mahanga|mehengi|costly|expensive)"
    r"|(?:mehenga|mehnga|mahanga|mehengi|mahenga|costly|priciest)\b"
    r"|most\s+expensive|priciest|costliest|highest\s+(?:price|priced|cost))\b"
    r"|सबसे\s+(?:महंगा|महंगी)"
)
# "100 rupees ka" names one exact price. A cap word such as under or tak keeps it a budget.
EXACT = re.compile(
    r"(?<![\w.])([0-9]{1,7}(?:\.[0-9]{1,2})?)\s*(?:rs\.?|rupees?|rupay[e]?|inr|₹|रुपये)?\s*"
    r"(?:ka|ki|ke|wala|wali|wale|only|exactly)\b|\b(?:exactly|exact)\s+₹?\s*[0-9]"
    r"|(?<![\w.])([0-9]{1,7})\s*(?:रुपये\s*)?(?:का|की|के|वाला|वाली)",
    re.I,
)
# "between 50 and 100", "50 se 100 ke beech", "50-100 rupees": an inclusive price range.
RANGE = re.compile(
    r"(?<![\w.])([0-9]{1,7}(?:[.][0-9]{1,2})?)\s*(?:rs\.?|rupees?|rupay[e]?|inr|₹|रुपये)?\s*"
    r"(?:-|–|to|se|and|aur|से|और)\s*(?:rs\.?|₹)?\s*([0-9]{1,7}(?:[.][0-9]{1,2})?)(?![\w.])",
    re.I,
)
RANGE_CONTEXT = re.compile(
    r"between|beech|range|₹|\b(?:rs|rupees?|rupay[e]?|inr|tak)\b|बीच|रुपये|तक", re.I
)
PRICE_LIST = re.compile(
    r"\bprice[\s-]*list\b|\bwith\s+(?:their\s+|the\s+)?(?:prices?|rates?|daam)\b"
    r"|\b(?:prices?|rates?|daam|kimat|keemat)\s+(?:of|ke\s+saath)\b"
    r"|\b(?:all|saare|sare|sabhi|sab)\s+(?:products?\s+)?(?:ki|ka|ke)?\s*(?:prices?|rates?|daam|kimat|keemat)\b"
    r"|\bprices?\s+(?:ke\s+saath|sahit)\b|कीमत\s+(?:के\s+साथ|सहित)|कीमतों\s+के\s+साथ|सभी\s+(?:प्रोडक्ट\s+)?की\s+कीमत",
    re.I,
)
BOUND = re.compile(
    r"\b(?:under|below|less than|within|up to|upto|budget|max|maximum|tak|andar|se kam|se sast[ai]|above|over|more than|at least)\b|से कम|तक|अंदर|बजट",
    re.I,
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


# A plain upper limit never needs a classifier guess, even next to words like "price".
UNDER = re.compile(
    r"\b(?:under|below|less than|within|up to|upto|maximum|max|budget|tak|andar)\b|\bbelows?\b"
)
NONE_IN_BUDGET = {
    "en": "I couldn't find a product under {limit}. The lowest starting price here is {cheapest}.",
    "hinglish": "{limit} se kam ka koi product nahi mila. Sabse kam starting price {cheapest} hai.",
    "hi": "{limit} से कम का कोई प्रोडक्ट नहीं मिला। सबसे कम शुरुआती कीमत {cheapest} है।",
}


NONE_ABOVE = {
    "en": "I couldn't find a product {word} {limit}. The highest starting price here is {highest}.",
    "hinglish": "{limit} {word} ka koi product nahi mila. Sabse zyada starting price {highest} hai.",
    "hi": "{limit} {word} का कोई प्रोडक्ट नहीं मिला। सबसे ज़्यादा शुरुआती कीमत {highest} है।",
}
FLOOR_WORD = {
    "en": ("above", "at least"),
    "hinglish": ("se upar", "ya usse zyada"),
    "hi": ("से ऊपर", "या उससे ज़्यादा"),
}

HEADS = {
    "en": {
        "under": "Under {a} · {n} products:",
        "upto": "Up to {a} · {n} products:",
        "between": "Between {a} and {b} · {n} products:",
        "exact": "At {a} · {n} products:",
        "above": "Above {a} · {n} products:",
        "atleast": "At least {a} · {n} products:",
        "lowest": "Lowest price {a} · {n} products:",
        "highest": "Highest price {a} · {n} products:",
        "all": "Prices · {n} products:",
    },
    "hinglish": {
        "under": "{a} se kam · {n} products:",
        "upto": "{a} tak · {n} products:",
        "between": "{a} se {b} ke beech · {n} products:",
        "exact": "{a} wale · {n} products:",
        "above": "{a} se zyada · {n} products:",
        "atleast": "Kam se kam {a} · {n} products:",
        "lowest": "Sabse kam price {a} · {n} products:",
        "highest": "Sabse zyada price {a} · {n} products:",
        "all": "Prices · {n} products:",
    },
    "hi": {
        "under": "{a} से कम · {n} प्रोडक्ट:",
        "upto": "{a} तक · {n} प्रोडक्ट:",
        "between": "{a} से {b} के बीच · {n} प्रोडक्ट:",
        "exact": "{a} वाले · {n} प्रोडक्ट:",
        "above": "{a} से ज़्यादा · {n} प्रोडक्ट:",
        "atleast": "कम से कम {a} · {n} प्रोडक्ट:",
        "lowest": "सबसे कम कीमत {a} · {n} प्रोडक्ट:",
        "highest": "सबसे ज़्यादा कीमत {a} · {n} प्रोडक्ट:",
        "all": "कीमतें · {n} प्रोडक्ट:",
    },
}


PRICE_SOME = {
    "en": "Prices of {n} Winkies products, lowest first. Showing {a}–{b}:",
    "hinglish": "Winkies ke {n} products ki price, sabse kam pehle. {a}–{b} dikha raha hoon:",
    "hi": "विंकीज़ के {n} प्रोडक्ट की कीमत, सबसे कम पहले। {a}–{b} दिखा रहे हैं:",
}
PRICE_BUTTON = {
    "en": ("Show next {k}", "show prices {a} to {b}"),
    "hinglish": ("Agle {k} dikhao", "prices {a} se {b} dikhao"),
    "hi": ("अगले {k} दिखाएँ", "कीमतें {a} से {b} दिखाओ"),
}
PRICE_FILLER = re.compile(r"\b(?:show|give|me|dikhao|dikhaiye)\b|दिखाओ|दिखाएँ", re.I)
PRICE_RANGE = re.compile(
    r"(?:prices?|कीमतें|कीमत)\s*(\d{1,3})\s*(?:to|se|-|–|से)\s*(\d{1,3})"
)


BOTH_WAYS = {
    "en": "Do you mean products under {limit}, or products above {limit}?",
    "hinglish": "Aap {limit} se kam ke products dekhna chahte hain ya {limit} se zyada ke?",
    "hi": "आप {limit} से कम के प्रोडक्ट देखना चाहते हैं या {limit} से ज़्यादा के?",
}


def money(value, currency):
    return f"{currency}{Decimal(value):g}"


def retitle(
    result,
    language,
    n,
    currency,
    budget,
    bounds,
    exact,
    edge=None,
    floor=None,
    pager=None,
):
    """Say what the list is (under ₹100, between two prices) instead of "Catalog matches"."""
    heads = HEADS[language if language in HEADS else "en"]
    if budget:
        key, a, b = ("under" if budget.strict else "upto"), budget.maximum, None
    elif bounds is not None:
        key, a, b = "between", bounds[0], bounds[1]
    elif exact is not None:
        key, a, b = "exact", exact, None
    elif floor is not None:
        key, a, b = ("above" if floor[1] else "atleast"), floor[0], None
    elif edge is not None:
        key, a, b = edge[0], edge[1], None
    else:
        key, a, b = "all", 0, None
    head = heads[key].format(
        a=money(a, currency), b=money(b, currency) if b is not None else "", n=n
    )
    if n == 1:
        head = head.replace(" products:", " product:")
    _, _, lines = result["answer"].partition("\n")
    if lines:
        result["answer"] = head + "\n" + lines
        cut = limit_list(result, language)
        first, total = pager or (1, n)
        if key == "all" and pager and (cut or first > 1):
            # The whole catalog by price, in pages. The button asks for an exact range.
            lang = language if language in PRICE_SOME else "en"
            last = first + len(result["sources"]) - 1
            _, _, rest = result["answer"].partition("\n")
            result["answer"] = (
                PRICE_SOME[lang].format(n=total, a=first, b=last) + "\n" + rest
            )
            step = min(LIST_LIMIT, total - last)
            if step > 0:
                label, ask = PRICE_BUTTON[lang]
                result["more"] = {
                    "label": label.format(k=step),
                    "question": ask.format(a=last + 1, b=last + step),
                }


def compare(
    index,
    project,
    provider,
    language,
    slugs,
    budget,
    minimum=False,
    selected=None,
    maximum=False,
    exact=None,
    bounds=None,
    floor=None,
    window=None,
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
    in_range = rows
    if budget:
        rows = [p for p in rows if budget.allows(Decimal(p["price"]))]
        if not rows and in_range and exact is None and bounds is None and not minimum:
            cheapest = min(Decimal(p["price"]) for p in in_range)
            text = NONE_IN_BUDGET[
                language if language in NONE_IN_BUDGET else "en"
            ].format(limit=f"₹{budget.maximum:g}", cheapest=f"₹{cheapest:.2f}")
            return refused(language, index.snapshot) | {
                "answer": text,
                "wording": "none_in_budget",
            }
    if exact is not None:
        rows = [p for p in rows if Decimal(p["price"]) == exact]
    if bounds is not None:
        rows = [p for p in rows if bounds[0] <= Decimal(p["price"]) <= bounds[1]]
    if floor is not None:
        limit, strict = floor
        rows = [
            p
            for p in rows
            if (Decimal(p["price"]) > limit if strict else Decimal(p["price"]) >= limit)
        ]
        if not rows and in_range:
            lang = language if language in NONE_ABOVE else "en"
            return refused(language, index.snapshot) | {
                "answer": NONE_ABOVE[lang].format(
                    word=FLOOR_WORD[lang][0 if strict else 1],
                    limit=money(limit, project.currency),
                    highest=f"₹{max(Decimal(p['price']) for p in in_range):.2f}",
                ),
                "wording": "none_in_budget",
            }
    rows.sort(key=lambda p: (Decimal(p["price"]), p["slug"]))
    if minimum and rows:
        edge = rows[-1] if maximum else rows[0]
        rows = [p for p in rows if Decimal(p["price"]) == Decimal(edge["price"])]
    if selected:
        rows = [p for p in rows if p["slug"] == selected]
    if not rows:
        return refused(language, index.snapshot)
    conditional = bool(budget or bounds or exact is not None or floor)
    # Only the whole saved catalog by price can be paged: every page is an exact slice.
    whole = (
        not conditional
        and not minimum
        and not selected
        and set(slugs) == set(index.products)
    )
    pager = (1, len(rows)) if whole else None
    if window:
        first, last = window
        if not whole or not 1 <= first <= last <= len(rows):
            return refused(language, index.snapshot)
        if last - first + 1 > LIST_LIMIT:
            return refused(language, index.snapshot)
        pager = (first, len(rows))
        rows = rows[first - 1 : last]
    if "pack" not in project.allowed_fields:
        rows = [dict(p, pack="") for p in rows]
    matches = Matches(
        language,
        rows,
        ("price",),
        "terms" if len(rows) == 1 and not conditional and not window else "browse",
    )
    result = render(matches, provider, index, project)
    if result["status"] == "answered":
        result["_budget"] = budget
        if len(rows) > 1 or conditional or window:
            edge = (
                ("highest" if maximum else "lowest", rows[0]["price"])
                if minimum
                else None
            )
            retitle(
                result,
                language,
                len(rows),
                project.currency,
                budget,
                bounds,
                exact,
                edge,
                floor,
                pager,
            )
    return result


def price_range(question, index, project, provider, language):
    """ "show prices 5 to 8": the exact slice of the lowest-first price list behind Show next."""
    if getattr(index, "scope", None) != project.scope or not index.products:
        return None
    text = " ".join(PRICE_FILLER.sub(" ", question.casefold()).split())
    found = PRICE_RANGE.fullmatch(text)
    if not found or project.currency != "₹":
        return None
    lang = parse(question, project, language).language
    result = compare(
        index,
        project,
        provider,
        lang,
        list(index.products),
        None,
        window=(int(found[1]), int(found[2])),
    )
    return result if result.get("status") == "answered" else None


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
    # "20rs" and "50inr" are a number and its unit.
    raw = re.sub(r"(\d)(rs|inr|rupees?|rupay[e]?)\b", r"\1 \2", raw)
    raw = re.sub(r"[a-z]{5,}", lambda m: correct(m.group(), SHOP_VOCAB), raw)
    bounds = None
    span = RANGE.search(raw)
    if span and RANGE_CONTEXT.search(raw):
        bounds = tuple(sorted(Decimal(span.group(i)) for i in (1, 2)))
        raw = RANGE.sub(" ", raw)
    amounts = MONEY.findall(raw)
    if len(amounts) == 1 and UNDER.search(raw) and FLOOR.search(raw) and not bounds:
        # "under 50 above": two opposite limits on one amount. Ask, never guess or say "no data".
        lang = language if language in BOTH_WAYS else "en"
        return refused(language, index.snapshot) | {
            "answer": BOTH_WAYS[lang].format(
                limit=money(Decimal(amounts[0]), project.currency)
            ),
            "wording": "range_clarify",
            # The two answers to the question itself, not generic suggestions.
            "tips": [
                f"products under {Decimal(amounts[0]):g} rupees",
                f"products above {Decimal(amounts[0]):g} rupees",
            ],
        }
    if len(amounts) == 2 and not bounds and UNDER.search(raw) and FLOOR.search(raw):
        # "above 50 under 100" is a range written with a limit on each side.
        bounds = tuple(sorted(Decimal(a) for a in amounts))
        raw = FLOOR.sub(" ", UNDER.sub(" ", MONEY.sub(" ", raw)))
        amounts = []
    floor = bool(FLOOR.search(raw)) and len(amounts) == 1 and not UNDER.search(raw)
    if any(c in raw for c in "$€£%<>+-−") or re.search(
        r"\d\s*[,/]\s*\d"
        if floor
        else r"\d\s*[,/]\s*\d|\b(?:more than|at least|over|above)\b",
        raw,
    ):
        return None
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
    elif (CHEAPEST.search(raw) or PRICIEST.search(raw)) and not amounts:
        intent = "cheapest"
    elif bounds:
        intent = "range"
    elif floor and not bounds:
        intent = "floor"
    elif PRICE_LIST.search(raw) and not amounts:
        intent = "pricelist"
    elif amounts and (
        SE_KAM.search(raw)
        or (UNDER.search(raw) and query.fields == ("price",))
        or (
            UNDER.search(raw)
            and not requested
            and not query.fields
            and re.search(r"\b(?:rs|rupees?|rupay[e]?|inr)\b", raw)
        )
    ):
        # "100 se kam" / "50 se sasta" is a plain cap; no classifier guess needed.
        intent = "budget"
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
    if intent in {"range", "pricelist"}:
        if "pack" in query.fields or project.currency != "₹" or amounts:
            return None
        result = compare(
            index,
            project,
            provider,
            lang,
            slugs,
            None,
            selected=selected,
            bounds=bounds,
        )
        result["_budget"] = None
        return result
    if intent == "floor":
        if "pack" in query.fields or project.currency != "₹":
            return None
        result = compare(
            index,
            project,
            provider,
            lang,
            slugs,
            None,
            selected=selected,
            floor=(Decimal(amounts[0]), not FLOOR_OPEN.search(raw)),
        )
        result["_budget"] = None
        return result
    if amounts and EXACT.search(raw) and not BOUND.search(raw):
        if "pack" in query.fields or project.currency != "₹":
            return None
        result = compare(
            index,
            project,
            provider,
            lang,
            slugs,
            None,
            selected=selected,
            exact=Decimal(amounts[0]),
        )
        result["_budget"] = None
        return result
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
        # "of those" narrows to the last list. Naming a product word starts a new search.
        if previous and not requested:
            slugs = [s for s in previous.slugs if s in slugs]
        return compare(
            index,
            project,
            provider,
            lang,
            slugs,
            budget,
            True,
            selected,
            maximum=bool(PRICIEST.search(raw)),
        )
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
        if matches.reason == "absent" and len(slugs) == 1 and not selected:
            # A category word (for example cupcake) names exactly one saved product.
            doc = index.products[slugs[0]]
            if "pack" not in project.allowed_fields:
                doc = dict(doc, pack="")
            matches = Matches(lang, [doc], (intent,), "terms")
        budget = None
    result = render(matches, provider, index, project)
    result["_budget"] = budget
    return result
