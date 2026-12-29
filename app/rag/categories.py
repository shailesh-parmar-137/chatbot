"""Product categories, counted and named from the saved product sections only."""

import re
from difflib import SequenceMatcher

from app.labels import source as source_label
from app.privacy import normalized
from app.projects import WINKIES
from app.rag.answers import LIST_LIMIT, limit_list, refused, render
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


CATEGORY_HEAD = {
    "en": "{category} · {n} {unit}:",
    "hinglish": "{category} category mein {n} {unit}:",
    "hi": "{category} कैटेगरी में {n} प्रोडक्ट:",
}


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
            if result["status"] == "answered":
                _, _, lines = result["answer"].partition("\n")
                head = CATEGORY_HEAD[query.language].format(
                    category=name,
                    n=len(slugs),
                    unit="product" if len(slugs) == 1 else "products",
                )
                result["answer"] = head + "\n" + lines
                limit_list(result, query.language)
                result["wording"] = "category_listing"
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
        "u",
        "ur",
        "we",
        "got",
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


LINK = re.compile(r"\b(?:links?|urls?|webpage|web\s*page|website|site)\b", re.I)
POLITE = {
    "can", "could", "would", "will", "u", "you", "i", "me", "my", "we", "please", "plz",
    "pls", "want", "need", "like", "to", "for", "the", "a", "an", "get", "send", "share",
    "mujhe", "chahiye", "bhejo", "do", "dena", "de", "dijiye", "kya", "kaise",
}  # fmt: skip
LINK_COPY = {
    "en": "You can browse all {n} Winkies products on the Products page.",
    "hinglish": "Winkies ke saare {n} products aap Products page par dekh sakte hain.",
    "hi": "विंकीज़ के सभी {n} प्रोडक्ट आप प्रोडक्ट पेज पर देख सकते हैं।",
}


def products_link(question, index, project, language):
    """ "Link of products": the website's own Products page, for a request with no product named."""
    if not callable(getattr(index, "sections", None)):
        return None
    if project.scope != WINKIES or index.scope != WINKIES:
        return None
    text = normalized(question).casefold()
    if not LINK.search(text) or not COUNT_NOUN.search(text):
        return None
    query = parse(question, project, language)
    if query.fields or query.size or re.search(r"\d", text):
        return None
    rest = LINK.sub(" ", LISTING.sub(" ", text))
    words = set(re.findall(r"[a-z]+", rest))
    if words - POLITE:
        return None
    lang = query.language
    result = refused(lang, index.snapshot)
    source = {"slug": "products", "name": "Products page"}
    return result | {
        "status": "answered",
        "answer": LINK_COPY[lang].format(n=len(index.products)),
        "wording": "products_link",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "catalog"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["category"],
                "section_ids": [],
                "selection": "products_link",
            }
        ],
        "page": "products",
    }


def without_link_words(question):
    """ "Give me link of Choco Swiss Roll" asks about the product: the link is added by the widget."""
    return " ".join(LINK.sub(" ", question).split())


BUY_Q = re.compile(
    r"\b(?:how|where|kahan|kaha|kidhar|kaise)\b[^?]*\b(?:find|buy|get|order|purchase|available|"
    r"milega|milta|mil|kharid\w*|khareed\w*|lu|lun|loon|le)\b",
    re.I,
)
PLATFORM_Q = re.compile(
    r"\b(?:platforms?|apps?|listed|sells?|sold|stores?|shops?|quick\s*commerce|online)\b",
    re.I,
)
ASK_WORD = re.compile(
    r"\b(?:which|what|where|kahan|kaha|kis|kise|konsa|konse|kaunsa|kaunse|kaun)\b", re.I
)
BUY_WORDS = {
    "platform", "platforms", "app", "apps", "listed", "sell", "sells", "sold", "which", "what",
    "kis", "konse", "kaunse", "konsa", "kaunsa", "pe", "par", "per", "on", "is", "are", "does",
    "do", "store", "stores", "shop", "shops", "online", "commerce", "quick",
    "how", "where", "can", "to", "find", "buy", "get", "order", "purchase", "available",
    "kahan", "kaha", "kidhar", "kaise", "milega", "milta", "mil", "kharid", "kharidu",
    "kharidun", "khareed", "lu", "lun", "loon", "le", "sakta", "sakte", "skta", "hu", "hoon",
    "in", "at", "from", "i", "we", "one", "some", "it", "them", "this", "that", "product",
    "products", "item", "items", "cake", "cakes",
}  # fmt: skip
SOLD_COPY = {
    "en": "You can see all {n} Winkies products on the Products page.",
    "hinglish": "Winkies ke saare {n} products aap Products page par dekh sakte hain.",
    "hi": "विंकीज़ के सभी {n} प्रोडक्ट आप प्रोडक्ट पेज पर देख सकते हैं।",
}


def where_to_buy(question, index, project, language, force=False):
    """ "How can I find / where to buy": the Products page plus the shops the website names."""
    sections = getattr(index, "sections", None)
    if not callable(sections) or project.scope != WINKIES or index.scope != WINKIES:
        return None
    text = normalized(question).casefold()
    if not force and not (
        BUY_Q.search(text) or (PLATFORM_Q.search(text) and ASK_WORD.search(text))
    ):
        return None
    query = parse(question, project, language)
    if query.fields or query.size or re.search(r"\d", text):
        return None
    words = set(re.findall(r"[a-z]+", LISTING.sub(" ", text)))
    if not force and words - BUY_WORDS - POLITE:
        return None
    shops = next(
        (
            " ".join(x.body.split())
            for x in sections()
            if x.slug == "home" and x.title == "Also available on" and x.body.strip()
        ),
        None,
    )
    if not shops:
        return None
    lang = query.language
    result = refused(lang, index.snapshot)
    source = {"slug": "products", "name": "Products page"}
    return result | {
        "status": "answered",
        "answer": SOLD_COPY[lang].format(n=len(index.products)) + " " + shops,
        "wording": "products_link",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "catalog"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["category"],
                "section_ids": [],
                "selection": "where_to_buy",
            }
        ],
        "page": "products",
    }


BUY_PRODUCT = {
    "en": "{name} has a link on {shops}. Open it from the buttons below. Price and availability can differ on each app.",
    "hinglish": "{name} ka link {shops} par hai. Neeche ke buttons se kholo. Har app par price aur availability alag ho sakti hai.",
    "hi": "{name} का लिंक {shops} पर है। नीचे के बटन से खोलें। हर ऐप पर कीमत और उपलब्धता अलग हो सकती है।",
}
NO_BUY_LINK = {
    "en": "I don't have a Blinkit, Zepto or Instamart link for {name}. You can see it on the Products page.",
    "hinglish": "{name} ke liye mere paas Blinkit, Zepto ya Instamart ka link nahi hai. Aap ise Products page par dekh sakte hain.",
    "hi": "{name} के लिए मेरे पास Blinkit, Zepto या Instamart का लिंक नहीं है। आप इसे प्रोडक्ट पेज पर देख सकते हैं।",
}
AND = {"en": " and ", "hinglish": " aur ", "hi": " और "}


def _join(names, language):
    sep = AND[language]
    if not names:
        return ""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + sep + names[-1]


PICTURE_Q = re.compile(
    r"\b(?:images?|pictures?|photos?|pics?|tasveer|tasvir|foto)\b|तस्वीर|फोटो", re.I
)
PICTURE_COPY = {
    "en": "Here is {name}.",
    "hinglish": "Ye raha {name}.",
    "hi": "ये रहा {name}।",
}
NO_PICTURE = {
    "en": "I don't have a picture of {name}.",
    "hinglish": "Mere paas {name} ki picture nahi hai.",
    "hi": "मेरे पास {name} की तस्वीर नहीं है।",
}


def product_picture(question, index, project, language, conn, previous=None):
    """ "Photo of Choco Swiss Roll": that product's card with its saved picture."""
    from app import media

    if project.scope != WINKIES or getattr(index, "scope", None) != WINKIES:
        return None
    if not PICTURE_Q.search(normalized(question)):
        return None
    slug = _named_slug(question, index, project)
    if slug is None:
        kept = getattr(previous, "slugs", ()) if previous else ()
        slug = kept[0] if len(kept) == 1 and kept[0] in index.products else None
    if slug is None:
        return None
    lang = parse(question, project, language).language
    product = index.products[slug]
    has_picture = bool(media.load(conn, [slug]).get(slug, {}).get("image"))
    source = {"name": product["name"], "slug": slug}
    return refused(lang, index.snapshot) | {
        "status": "answered",
        "answer": (PICTURE_COPY if has_picture else NO_PICTURE)[lang].format(
            name=product["name"]
        ),
        "wording": "product_picture",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "catalog"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["name"],
                "section_ids": [],
                "selection": "product_picture",
            }
        ],
    }


SHOP_NAME = re.compile(r"\b(?:blinkit|zepto|instamart|swiggy)\b", re.I)


def _named_slug(question, index, project):
    """The one product the visitor named in full. "Mini Swiss Roll Choco" beats "Choco Swiss Roll"."""
    from app.rag.query import tokens

    brand = tokens(project.name, project.aliases)
    asked = tokens(question, project.aliases)
    found = {
        slug: name
        for slug, row in index.products.items()
        if (name := tokens(row["name"], project.aliases) - brand) and name <= asked
    }
    best = [s for s, n in found.items() if not any(n < m for m in found.values())]
    return best[0] if len(best) == 1 else None


def buy_product(question, index, project, language, conn, previous=None):
    """ "Where can I buy Choco Swiss Roll": that product's own platform links, never a guess."""
    from app import media

    if project.scope != WINKIES or getattr(index, "scope", None) != WINKIES:
        return None
    text = normalized(question).casefold()
    if not (
        BUY_Q.search(text)
        or SHOP_NAME.search(text)
        or (PLATFORM_Q.search(text) and ASK_WORD.search(text))
    ):
        return None
    slug = _named_slug(question, index, project)
    if slug is None:
        # "isko kahan se kharidun" right after one product keeps that product.
        kept = getattr(previous, "slugs", ()) if previous else ()
        slug = kept[0] if len(kept) == 1 and kept[0] in index.products else None
    if slug is None:
        return None
    lang = parse(question, project, language).language
    product = index.products[slug]
    links = media.load(conn, [slug]).get(slug, {}).get("links", [])
    shops = _join([link["label"] for link in links], lang)
    template = BUY_PRODUCT if links else NO_BUY_LINK
    source = {"name": product["name"], "slug": slug}
    return refused(lang, index.snapshot) | {
        "status": "answered",
        "answer": template[lang].format(name=product["name"], shops=shops),
        "wording": "buy_links",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "catalog"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["name"],
                "section_ids": [],
                "selection": "buy_product",
            }
        ],
    }


HOME_COPY = {
    "en": "Here is the Winkies website.",
    "hinglish": "Ye raha Winkies ka website.",
    "hi": "ये रही विंकीज़ की वेबसाइट।",
}


def website_link(question, index, project, language, force=False):
    """ "Winkies website link": the home page, when nothing else is asked."""
    if not callable(getattr(index, "sections", None)):
        return None
    if project.scope != WINKIES or index.scope != WINKIES:
        return None
    text = normalized(question).casefold()
    if not force and not LINK.search(text):
        return None
    query = parse(question, project, language)
    if query.fields or query.size or re.search(r"\d", text):
        return None
    rest = LINK.sub(" ", LISTING.sub(" ", text))
    if not force and set(re.findall(r"[a-z]+", rest)) - POLITE - {
        "home",
        "homepage",
        "main",
        "official",
    }:
        return None
    lang = query.language
    result = refused(lang, index.snapshot)
    source = {"slug": "home", "name": "Winkies website"}
    return result | {
        "status": "answered",
        "answer": HOME_COPY[lang],
        "wording": "website_link",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "website"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["page"],
                "section_ids": [],
                "selection": "website_link",
            }
        ],
        "page": "home",
    }


ALL_Q = re.compile(
    r"\b(?:listing|listings|list|all|every|saare|sare|sabhi|sab|show|display|dikhao|dikhaiye|"
    r"catalogu?e?|menu|range|lineup|collection)\b|दिखाओ|सभी|सारे",
    re.I,
)
ALL_NOUN = re.compile(
    r"\b(?:products?|items?|cakes?|listings?|catalogu?e?|menu|range|flavou?rs?|variants?|varieties|variety)\b|प्रोडक्ट",
    re.I,
)
WHOLE_NOUN = re.compile(
    r"\b(?:products?|items?|listings?|catalogu?e?|menu|flavou?rs?|variants?|varieties|variety)\b|प्रोडक्ट",
    re.I,
)
ALL_SOME = {
    "en": "Showing {a}–{b} of {n} Winkies products:",
    "hinglish": "Winkies ke {n} products me se {a}–{b}:",
    "hi": "विंकीज़ के {n} प्रोडक्ट में से {a}–{b}:",
}
MORE_BUTTON = {
    "en": ("Show next {k}", "show products {a} to {b}"),
    "hinglish": ("Agle {k} dikhao", "products {a} se {b} dikhao"),
    "hi": ("अगले {k} दिखाएँ", "प्रोडक्ट {a} से {b} दिखाओ"),
}
RANGE_FILLER = re.compile(r"\b(?:show|give|me|dikhao|dikhaiye)\b|दिखाओ|दिखाएँ", re.I)
RANGE_Q = re.compile(r"(?:products?|प्रोडक्ट)\s*(\d{1,3})\s*(?:to|se|-|–|से)\s*(\d{1,3})")
ALL_COPY = {
    "en": "All {n} Winkies products:",
    "hinglish": "Winkies ke saare {n} products:",
    "hi": "विंकीज़ के सभी {n} प्रोडक्ट:",
}


def all_products(question, index, project, provider, language, force=False):
    """ "Product listing" or "show all products": every product with price and pack, and the page."""
    if not callable(getattr(index, "sections", None)):
        return None
    if project.scope != WINKIES or index.scope != WINKIES:
        return None
    text = normalized(question).casefold()
    # "give me product" names the whole catalog too; a bare "cake" does not.
    if not force and (
        not ALL_NOUN.search(text) or not (ALL_Q.search(text) or WHOLE_NOUN.search(text))
    ):
        return None
    query = parse(question, project, language)
    # "product details" with no product named asks for the catalog too.
    if (
        query.fields not in ((), ("description",))
        or query.size
        or re.search(r"\d", text)
    ):
        return None
    rest = LINK.sub(" ", LISTING.sub(" ", ALL_Q.sub(" ", ALL_NOUN.sub(" ", text))))
    if not force and (
        set(re.findall(r"[a-z]+", rest))
        - POLITE
        - {"cake", "cakes", "item", "items", "me"}
    ):
        return None
    docs = sorted(index.products.values(), key=lambda p: p["name"])
    if not docs:
        return None
    if "pack" not in project.allowed_fields:
        docs = [dict(d, pack="") for d in docs]
    fields = tuple(f for f in ("price", "pack") if f in project.allowed_fields)
    result = render(
        Matches(query.language, docs, fields, "browse"), provider, index, project
    )
    if result["status"] != "answered":
        return None
    head, _, lines = result["answer"].partition("\n")
    result["answer"] = ALL_COPY[query.language].format(n=len(docs)) + "\n" + lines
    if limit_list(result, query.language):
        shown = len(result["sources"])
        result["answer"] = result["answer"].replace(
            ALL_COPY[query.language].format(n=len(docs)),
            ALL_SOME[query.language].format(a=1, b=shown, n=len(docs)),
            1,
        )
        _more_button(result, query.language, shown, len(docs))
    result["wording"] = "all_products"
    result["page"] = "products"
    return result


def _more_button(result, language, last, total):
    """A button for the next few products. It asks for an exact range, so it needs no memory."""
    k = min(LIST_LIMIT, total - last)
    if k <= 0:
        return
    label, ask = MORE_BUTTON[language]
    result["more"] = {
        "label": label.format(k=k),
        "question": ask.format(a=last + 1, b=last + k),
    }


def product_range(question, index, project, provider, language):
    """ "show products 5 to 8": the exact slice of the A-Z catalog behind the Show next button."""
    if not callable(getattr(index, "sections", None)):
        return None
    if project.scope != WINKIES or getattr(index, "scope", None) != WINKIES:
        return None
    text = " ".join(RANGE_FILLER.sub(" ", normalized(question).casefold()).split())
    found = RANGE_Q.fullmatch(text)
    if not found:
        return None
    first, last = int(found[1]), int(found[2])
    docs = sorted(index.products.values(), key=lambda p: p["name"])
    if not 1 <= first <= last <= len(docs) or last - first + 1 > LIST_LIMIT:
        return None
    query = parse(question, project, language)
    chosen = docs[first - 1 : last]
    if "pack" not in project.allowed_fields:
        chosen = [dict(d, pack="") for d in chosen]
    fields = tuple(f for f in ("price", "pack") if f in project.allowed_fields)
    result = render(
        Matches(query.language, chosen, fields, "browse"), provider, index, project
    )
    if result["status"] != "answered":
        return None
    _, _, lines = result["answer"].partition("\n")
    result["answer"] = (
        ALL_SOME[query.language].format(a=first, b=last, n=len(docs)) + "\n" + lines
    )
    _more_button(result, query.language, last, len(docs))
    result["wording"] = "all_products"
    result["page"] = "products"
    return result


CURRENCY_Q = re.compile(r"\bcurr?[ae]n[cs]y\b|\bcurrenc\w*|मुद्रा|करेंसी", re.I)
CURRENCY_WORDS = {
    "which", "what", "whats", "is", "are", "use", "used", "uses", "using", "in", "this", "that",
    "of", "price", "prices", "pricing", "payment", "pay", "accepted", "kaunsi", "konsi", "kaun",
    "ki", "ka", "ke", "hai", "hota", "hoti", "hain", "kya", "me", "mein", "winkies", "website",
    "site", "currency", "give", "tell", "batao", "bataiye", "the", "a", "an",
}  # fmt: skip
CURRENCY_NAMES = {
    "en": "Prices on Winkies are in Indian rupees ({symbol}).",
    "hinglish": "Winkies par prices Indian rupees ({symbol}) mein hain.",
    "hi": "विंकीज़ पर कीमतें भारतीय रुपये ({symbol}) में हैं।",
}
CURRENCY_OTHER = {
    "en": "Prices on Winkies are shown in {symbol}.",
    "hinglish": "Winkies par prices {symbol} mein dikhaye jaate hain.",
    "hi": "विंकीज़ पर कीमतें {symbol} में दिखाई जाती हैं।",
}


def currency_answer(question, index, project, language, force=False):
    """ "Which currency": the symbol the catalog prices are saved and shown in."""
    if not callable(getattr(index, "sections", None)):
        return None
    if project.scope != WINKIES or index.scope != WINKIES:
        return None
    text = normalized(question).casefold()
    if not force and not CURRENCY_Q.search(text):
        return None
    query = parse(question, project, language)
    if query.fields not in ((), ("price",)) or query.size or re.search(r"\d", text):
        return None
    leftover = set(re.findall(r"[a-z]+", CURRENCY_Q.sub(" ", text)))
    if not force and leftover - CURRENCY_WORDS - POLITE:
        return None
    if not any(p["price"] for p in index.products.values()):
        return None
    lang = query.language
    copy = CURRENCY_NAMES if project.currency == "₹" else CURRENCY_OTHER
    result = refused(lang, index.snapshot)
    source = {"slug": "products", "name": "Products page"}
    return result | {
        "status": "answered",
        "answer": copy[lang].format(symbol=project.currency),
        "wording": "currency",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "catalog"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["price"],
                "section_ids": [],
                "selection": "currency",
            }
        ],
        "page": "products",
    }
