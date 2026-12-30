"""Resolve a nutrition question to one reviewed product label in this snapshot."""

import re

from app.knowledge.nutrition import HEADING, SUFFIX, unpack
from app.labels import source as source_label
from app.projects import WINKIES
from app.rag.answers import refused, render
from app.rag.query import DIGITS, REFERENCE, SIZE, correct, parse, tokens
from app.rag.retrieval import Matches, retrieve

NUTRIENTS = {
    "Energy": "calories calorie kcal kcals energy cal कैलोरी ऊर्जा",
    "Carbohydrate": "carbs carb carbohydrate carbohydrates कार्बोहाइड्रेट",
    "Total sugar": "sugar sugars suger sugr chini cheeni शुगर चीनी",
    "Protein": "protein proteins protien प्रोटीन",
    "Total fat": "fat fats फैट वसा",
    "Sodium": "sodium सोडियम",
    "Cholesterol": "cholesterol कोलेस्ट्रॉल",
    # Recognize questions that the current label columns cannot answer.
    "Fibre": "fibre fiber फाइबर",
    "Salt": "salt namak नमक",
    "Calcium": "calcium कैल्शियम",
    "Vitamin": "vitamins vitamin विटामिन",
}
TOPIC = set(
    "nutrition nutritional nutritions nutrient nutrients पोषण न्यूट्रिशन पौष्टिक".split()
)
NUTRIENT_WORDS = {
    w for t in NUTRIENTS.values() for w in t.split() if len(w) >= 5 and w.isascii()
}
ATTRIBUTES = TOPIC.union(*(terms.split() for terms in NUTRIENTS.values()))
QUALIFIERS = set(
    "label table chart facts values value per contains contain has there total added trans saturated and कितना कितनी और प्रति पोषक तत्व".split()
)

_LIVE = not __import__("app.labels", fromlist=["STAGE"]).STAGE
INTRO = {
    "en": "The staging label for {name} lists these approximate values per 100 g.",
    "hinglish": "{name} ke staging label par har 100 g ke liye ye approximate values hain.",
    "hi": "{name} के स्टेजिंग लेबल पर प्रति 100 ग्राम के अनुमानित मान ये हैं।",
}
WARNING = {
    "en": "Another product has the same label in staging. Please check your pack to confirm.",
    "hinglish": "Staging mein ek aur product par yahi label hai. Apne pack ka label zaroor check karein.",
    "hi": "स्टेजिंग में एक और प्रोडक्ट पर यही लेबल है। अपने पैक का लेबल ज़रूर जाँचें।",
}
if _LIVE:
    INTRO = {
        "en": "The label for {name} lists these approximate values per 100 g.",
        "hinglish": "{name} ke label par har 100 g ke liye ye approximate values hain.",
        "hi": "{name} के लेबल पर प्रति 100 ग्राम के अनुमानित मान ये हैं।",
    }
    WARNING = {
        "en": "Another product has the same label. Please check your pack to confirm.",
        "hinglish": "Ek aur product par yahi label hai. Apne pack ka label zaroor check karein.",
        "hi": "एक और प्रोडक्ट पर यही लेबल है। अपने पैक का लेबल ज़रूर जाँचें।",
    }
MISSING = {
    "en": "I couldn't confirm those nutrition details for this product. Please check the label on your pack.",
    "hinglish": "Is product ki ye nutrition details confirm nahi ho paayi. Apne pack ka label check karein.",
    "hi": "इस प्रोडक्ट की पोषण संबंधी यह जानकारी नहीं मिली। कृपया अपने पैक का लेबल देखें।",
}
WHICH = {
    "en": "Which Winkies product would you like the nutrition label for?",
    "hinglish": "Aapko Winkies ke kis product ki nutrition details chahiye?",
    "hi": "आप किस Winkies प्रोडक्ट की पोषण संबंधी जानकारी चाहते हैं?",
}


def nutrition_answer(question, index, project, provider, language, previous, selected):
    # "cholestreol" is still cholesterol: fix typos of nutrient words only.
    words = {correct(w, NUTRIENT_WORDS) for w in tokens(question, project.aliases)}
    if not words & ATTRIBUTES or project.scope != WINKIES or index.scope != WINKIES:
        return None
    query = parse(question, project, language)
    names = (
        {correct(t, NUTRIENT_WORDS) for t in query.terms}
        - ATTRIBUTES
        - REFERENCE
        - QUALIFIERS
        - {"serving", "piece"}
    )
    # Preserve general FAQs about fats and oils, which are not product labels.
    if "oils" in words and "fats" in words and not previous and not words & TOPIC:
        return None
    unavailable = refused(query.language, index.snapshot)
    if "description" not in project.allowed_fields:
        return unavailable
    # A nutrition query must never borrow a different product's context.
    if names:
        # Ask for the product record. "Veg" in a name is an identity term,
        # never evidence of a dietary property.
        matches = retrieve(
            "about " + " ".join(sorted(names)),
            index,
            provider,
            project,
            language,
            selected,
        )
        records = matches.docs
    elif (
        previous
        and previous.scope == project.scope
        and previous.snapshot_id == index.snapshot_id
    ):
        records = [
            index.products[s] for s in previous.slugs if not selected or s == selected
        ]
    else:
        records = []
    if not records:
        return unavailable | {"wording": "which", "answer": WHICH[query.language]}
    if len(records) > 1:
        if "pack" not in project.allowed_fields:
            records = [dict(p, pack="") for p in records]
        result = render(
            Matches(query.language, records, (), "ambiguous"), provider, index, project
        )
        if previous and not names:
            result["_budget"] = previous.budget
        return result
    product = records[0]
    slug = product["slug"]
    missing = unavailable | {
        "missing_fields": ["nutrition"],
        "answer": MISSING[query.language],
        "wording": "missing_nutrition",
    }
    if previous and previous.slugs == (slug,):
        missing["_keep_context"] = True
    if (
        (query.size and query.size != (100, "g"))
        or len(SIZE.findall(question.lower().translate(DIGITS))) > 1
        or words & {"pack", "packet", "serving", "piece", "पैक"}
    ):
        return missing
    pages = [
        (i, page)
        for i, page in enumerate(index.sections())
        if page.slug.startswith("products/") and page.title.endswith(SUFFIX)
    ]
    labels = [
        (i, page)
        for i, page in pages
        if page.slug == "products/" + slug and page.title == product["name"] + SUFFIX
    ]
    if len(labels) != 1:
        return missing
    ordinal, page = labels[0]
    digest, lines = unpack(page)
    requested = {
        name
        for name, aliases in NUTRIENTS.items()
        if words.intersection(aliases.split())
    }
    if "added" in words:
        requested.discard("Total sugar")
        requested.add("Added sugar")
    for prefix in ("saturated", "trans"):
        if prefix in words:
            requested.discard("Total fat")
            requested.add(prefix.capitalize() + " fat")
    chosen = [
        line
        for line in lines
        if not requested or any(line.startswith(k + " ") for k in requested)
    ]
    if requested and len(chosen) != len(requested):
        return missing
    shared = any(
        other.slug != page.slug and unpack(other)[0] == digest for _, other in pages
    )
    reply = (
        INTRO[query.language].format(name=product["name"])
        + "\n"
        + "\n".join("• " + line for line in chosen)
    )
    evidence = page.title + "\n" + HEADING + "\n" + "\n".join(lines)
    if shared:
        reply += "\n" + WARNING[query.language]
        evidence += "\n" + WARNING[query.language]
    source = {"name": product["name"], "slug": slug}
    return unavailable | {
        "status": "answered",
        "wording": "nutrition_label",
        "answer": evidence,
        "reply": reply,
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "nutrition label"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["name", "nutrition"],
                "section_ids": [ordinal],
                "selection": "product_label",
            }
        ],
        "_budget": previous.budget if previous and slug in previous.slugs else None,
    }


# "Lowest sugar product": a plain comparison of the reviewed per-100 g labels. It names the
# values and never says that a product is healthy, low-sugar or suitable for anyone.
RANK_LOW = {
    "low",
    "lower",
    "lowest",
    "least",
    "less",
    "minimum",
    "min",
    "kam",
    "kum",
    "kamse",
}
RANK_HIGH = {
    "high",
    "higher",
    "highest",
    "most",
    "more",
    "maximum",
    "max",
    "zyada",
    "jyada",
}
RANKABLE = (
    "Energy",
    "Carbohydrate",
    "Total sugar",
    "Protein",
    "Total fat",
    "Sodium",
    "Cholesterol",
)
RANK_FILLER = set(
    "give me show tell which what whats is are has have with in of the a an product products "
    "item items cake cakes winkies per 100 g gram grams batao dikhao dikhaiye konsa kaunsa kaun "
    "konse kaunse wala wale wali hai hain ho do de for and or any one some top best sabse sa si ka ki ke kya".split()
)  # fmt: skip
RANK_HEAD = {
    "en": "{rank} {nutrient} per 100 g, from the reviewed labels (approximate):",
    "hinglish": "{rank} {nutrient} per 100 g, reviewed labels ke hisaab se (approximate):",
    "hi": "{rank} {nutrient} प्रति 100 ग्राम, समीक्षित लेबल के अनुसार (अनुमानित):",
}
RANK_WORD = {
    "en": ("Lowest", "Highest"),
    "hinglish": ("Sabse kam", "Sabse zyada"),
    "hi": ("सबसे कम", "सबसे ज़्यादा"),
}
RANK_SHARED = {
    "en": "Some of these products show the same label in staging.",
    "hinglish": "Inme se kuch products par staging mein ek hi label hai.",
    "hi": "इनमें से कुछ प्रोडक्ट पर स्टेजिंग में एक ही लेबल है।",
}
LABEL_LINE = re.compile(r"(.+?) (\d+(?:\.\d+)?) (kcal|g|mg)")


def nutrient_rank(question, index, project, provider, language):
    """ "Give me low sugar product": the products with the lowest (or highest) reviewed value."""
    if project.scope != WINKIES or getattr(index, "scope", None) != WINKIES:
        return None
    if "description" not in project.allowed_fields or not callable(
        getattr(index, "sections", None)
    ):
        return None
    words = {correct(w, NUTRIENT_WORDS) for w in tokens(question, project.aliases)}
    low, high = words & RANK_LOW, words & RANK_HIGH
    nutrients = [name for name in RANKABLE if words & set(NUTRIENTS[name].split())]
    if len(nutrients) != 1 or bool(low) == bool(high):
        return None
    nutrient = nutrients[0]
    leftover = (
        words
        - RANK_LOW
        - RANK_HIGH
        - RANK_FILLER
        - set(NUTRIENTS[nutrient].split())
        - TOPIC
        - QUALIFIERS
        - {"free", "no"}
    )
    # A named product, a size or any other topic is a different question.
    if (
        leftover
        or {"free", "no"} & words
        or re.search(r"\d", question.replace("100", ""))
    ):
        return None
    values, digests = [], []
    for page in index.sections():
        if not (page.slug.startswith("products/") and page.title.endswith(SUFFIX)):
            continue
        slug = page.slug.split("/", 1)[1]
        if slug not in index.products:
            continue
        try:
            digest, lines = unpack(page)
        except ValueError:
            continue
        digests.append(digest)
        found = next(
            (
                m
                for line in lines
                if (m := LABEL_LINE.fullmatch(line)) and m[1] == nutrient
            ),
            None,
        )
        if found:
            values.append(
                (float(found[2]), slug, f"{nutrient} {found[2]} {found[3]}", digest)
            )
    if len(values) < 2:
        return None
    values.sort(key=lambda v: (v[0] if low else -v[0], index.products[v[1]]["name"]))
    top = values[:4]
    # Two products can show the same label picture in staging. Say so rather than hide it.
    shared = any(digests.count(v[3]) > 1 for v in top)
    lang = parse(question, project, language).language
    result = refused(lang, index.snapshot)
    sources = [
        {"name": index.products[slug]["name"], "slug": slug} for _, slug, _, _ in top
    ]
    head = RANK_HEAD[lang].format(
        rank=RANK_WORD[lang][0 if low else 1], nutrient=nutrient.lower()
    )
    if shared:
        head += " " + RANK_SHARED[lang]
    return result | {
        "status": "answered",
        "wording": "nutrient_rank",
        "answer": head
        + "\n"
        + "\n".join(
            f"• {src['name']} · {note}"
            for src, (_, _, note, _) in zip(sources, top, strict=True)
        ),
        "sources": sources,
        "citations": [
            src
            | {
                "source": source_label(project.name, "nutrition label"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["name", "nutrition"],
                "section_ids": [],
                "selection": "nutrient_rank",
            }
            for src in sources
        ],
        "card_notes": {slug: note + " per 100 g" for _, slug, note, _ in top},
    }
